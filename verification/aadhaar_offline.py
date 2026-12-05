from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET


MAX_ZIP_BYTES = 10 * 1024 * 1024
MAX_XML_BYTES = 5 * 1024 * 1024


class AadhaarVerificationError(Exception):
    """Raised when an Offline e-KYC package cannot be safely verified."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find_element(root: ET.Element, wanted: str):
    for element in root.iter():
        if _local_name(element.tag).lower() == wanted.lower():
            return element
    return None


def _extract_xml_from_zip(zip_bytes: bytes, share_phrase: str) -> bytes:
    if len(zip_bytes) > MAX_ZIP_BYTES:
        raise AadhaarVerificationError("ZIP exceeds the 10 MB upload limit.")
    try:
        with zipfile.ZipFile(BytesIO(zip_bytes)) as archive:
            candidates = [
                info for info in archive.infolist()
                if not info.is_dir() and info.filename.lower().endswith(".xml")
            ]
            if len(candidates) != 1:
                raise AadhaarVerificationError(
                    f"Expected exactly one XML file in the ZIP; found {len(candidates)}."
                )
            info = candidates[0]
            if info.file_size > MAX_XML_BYTES:
                raise AadhaarVerificationError("XML exceeds the 5 MB extraction limit.")
            if info.file_size > max(info.compress_size, 1) * 100:
                raise AadhaarVerificationError("Suspicious ZIP compression ratio rejected.")
            try:
                return archive.read(info, pwd=share_phrase.encode("utf-8"))
            except (RuntimeError, zipfile.BadZipFile) as exc:
                raise AadhaarVerificationError(
                    "Could not decrypt the ZIP. Check the share phrase and ZIP file."
                ) from exc
    except zipfile.BadZipFile as exc:
        raise AadhaarVerificationError("The uploaded file is not a valid ZIP archive.") from exc


def verify_aadhaar_offline_zip(
    zip_bytes: bytes,
    share_phrase: str,
    certificate_path: str | Path,
) -> dict:
    """
    Decrypt and verify an Aadhaar Offline e-KYC XML package.

    Signature verification is delegated to the system xmlsec1 executable and
    a separately obtained UIDAI public certificate. Identity fields are
    returned only after the XML signature passes verification.
    """
    if not share_phrase:
        raise AadhaarVerificationError("Enter the ZIP share phrase.")
    cert = Path(certificate_path)
    if not cert.is_file():
        raise AadhaarVerificationError(
            "UIDAI public certificate is missing. Save the official certificate "
            "as certificates/uidai_public_certificate.cer."
        )
    xmlsec = shutil.which("xmlsec1")
    if not xmlsec:
        raise AadhaarVerificationError(
            "xmlsec1 is not installed. Install the XML Security command-line tool "
            "and make sure 'xmlsec1' is available on PATH. Signature verification "
            "has NOT been performed."
        )

    xml_bytes = _extract_xml_from_zip(zip_bytes, share_phrase)
    if re.search(br"<!DOCTYPE|<!ENTITY", xml_bytes, flags=re.IGNORECASE):
        raise AadhaarVerificationError("DOCTYPE/entity declarations are not accepted.")
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise AadhaarVerificationError(f"Invalid XML: {exc}") from exc

    signature = _find_element(root, "Signature")
    if signature is None:
        raise AadhaarVerificationError("XML digital signature element was not found.")

    with tempfile.TemporaryDirectory(prefix="satyatrace_") as temp_dir:
        temp_path = Path(temp_dir)
        xml_path = temp_path / "offline_kyc.xml"
        xml_path.write_bytes(xml_bytes)

        # UIDAI distributes a .cer file; normalize DER certificates to PEM
        # because the xmlsec1 option below explicitly expects PEM.
        cert_bytes = cert.read_bytes()
        cert_for_xmlsec = cert
        if b"-----BEGIN CERTIFICATE-----" not in cert_bytes:
            openssl = shutil.which("openssl")
            if not openssl:
                raise AadhaarVerificationError(
                    "The UIDAI .cer file appears to be DER encoded. Install OpenSSL "
                    "so SatyaTrace can convert it to PEM for signature verification."
                )
            pem_path = temp_path / "uidai_public_certificate.pem"
            converted = subprocess.run(
                [openssl, "x509", "-inform", "DER", "-in", str(cert),
                 "-outform", "PEM", "-out", str(pem_path)],
                capture_output=True, text=True, timeout=10, check=False,
            )
            if converted.returncode != 0:
                raise AadhaarVerificationError(
                    "Could not parse the UIDAI certificate as DER or PEM: "
                    + (converted.stderr or converted.stdout or "OpenSSL conversion failed")[:800]
                )
            cert_for_xmlsec = pem_path

        command = [
            xmlsec, "--verify", "--pubkey-cert-pem", str(cert_for_xmlsec),
            "--enabled-reference-uris", "empty,same-doc",
            str(xml_path),
        ]
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=20, check=False
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "No verifier details").strip()
            raise AadhaarVerificationError(
                "UIDAI XML signature verification FAILED. Do not trust the extracted "
                f"identity fields. Verifier detail: {detail[:1200]}"
            )

    poi = _find_element(root, "Poi")
    poa = _find_element(root, "Poa")
    if poi is None:
        raise AadhaarVerificationError("Signed XML does not contain a Poi identity element.")

    def attr(element, key):
        return (element.attrib.get(key) or "").strip() if element is not None else ""

    address_parts = []
    if poa is not None:
        for key in ("careof", "house", "street", "loc", "vtc", "subdist", "dist", "state", "pc", "country"):
            value = attr(poa, key)
            if value:
                address_parts.append(value)

    return {
        "signature_valid": True,
        "verification_status": "UIDAI SIGNATURE VALID",
        "reference_id": root.attrib.get("referenceId", ""),
        "name": attr(poi, "name"),
        "dob": attr(poi, "dob"),
        "gender": attr(poi, "gender"),
        "address": ", ".join(address_parts),
        "data_source": "Aadhaar Offline Paperless e-KYC XML",
        "note": (
            "The XML signature was verified against the configured certificate. "
            "This validates the signed XML content, not the identity of the person "
            "presenting it or a separate PDF/image."
        ),
    }
