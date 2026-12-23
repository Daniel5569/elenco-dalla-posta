"""Con la cifratura il programma deve rifiutare un server che non dimostra chi e', PRIMA di mandare la password."""
import socket
import ssl
import threading
from pathlib import Path

import pytest

from elenco import casella

QUI = Path(__file__).parent / "certificato"  # certificato fatto in casa, solo per questa prova


def test_certificato_falso_rifiutato():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(QUI / "finto.pem", QUI / "finto-chiave.pem")
    ricevuto = []
    s = socket.create_server(("127.0.0.1", 0))
    s.settimeout(10)

    def servi():
        try:
            c, _ = s.accept()
            c.settimeout(5)
            with ctx.wrap_socket(c, server_side=True) as t:
                t.sendall(b"* OK finto\r\n")
                ricevuto.append(t.recv(1000))
        except OSError:
            pass

    f = threading.Thread(target=servi, daemon=True)
    f.start()
    try:
        with pytest.raises(ssl.SSLCertVerificationError):
            casella._collega("localhost", s.getsockname()[1], True)
    finally:
        f.join(10)
        s.close()
    assert not any(ricevuto), "il server falso non deve ricevere niente"
