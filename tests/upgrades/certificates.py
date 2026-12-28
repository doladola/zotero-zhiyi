"""One short-lived test CA. Neither the OS nor browser trust stores are touched."""
import os
import shutil
import ssl
import subprocess
from pathlib import Path


def openssl():
    binary = shutil.which("openssl")
    if not binary and os.name == "nt":
        git = shutil.which("git")
        if git:
            bundled = Path(git).parents[1] / "usr/bin/openssl.exe"
            if bundled.is_file():
                return str(bundled)
    if not binary:
        raise RuntimeError("OpenSSL required for HTTPS tests")
    return binary


def contexts(folder, *, address="127.0.0.1"):
    binary = openssl()

    def run(*args):
        result = subprocess.run([binary, *args], cwd=folder, timeout=15,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        if result.returncode:
            raise RuntimeError("OpenSSL failed to create temporary test certificates")

    (folder / "test.cnf").write_text(
        "[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=Test service\n"
        "[leaf]\nbasicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n"
        f"subjectAltName=IP:{address}\n", "ascii")
    req = ("req", "-config", "test.cnf", "-new", "-newkey", "ec",
           "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes")
    run(*req, "-x509", "-days", "1", "-subj", "/CN=Temporary test CA",
        "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign",
        "-keyout", "ca.key", "-out", "ca.pem")
    run(*req, "-keyout", "server.key", "-out", "request.csr")
    run("x509", "-req", "-in", "request.csr", "-days", "1", "-CA", "ca.pem",
        "-CAkey", "ca.key", "-CAcreateserial", "-extfile", "test.cnf", "-extensions",
        "leaf", "-out", "server.pem")
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(folder / "server.pem", folder / "server.key")
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.load_verify_locations(cafile=str(folder / "ca.pem"))
    return server, client
