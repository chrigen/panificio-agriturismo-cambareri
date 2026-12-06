"""Sceglie la libreria Firebird giusta per la versione dell'archivio."""
import os
import struct

FB25_HOME = os.environ.get("FB25_HOME", "/opt/firebird25")
FB3_CLIENT = os.environ.get("FB3_CLIENT", "/usr/lib/x86_64-linux-gnu/libfbclient.so.2")


def read_ods(path):
    """Legge dimensione pagina e versione ODS dalla pagina di intestazione."""
    with open(path, "rb") as f:
        head = f.read(64)
    if len(head) < 20 or head[0] != 1:  # la pagina 0 deve essere di tipo "header"
        raise ValueError("Il file non sembra un database Firebird")
    page_size, ods = struct.unpack_from("<HH", head, 16)
    return page_size, ods & 0x7FFF


def load_firebird(ods):
    import fdb

    if ods == 11:
        os.environ["FIREBIRD"] = FB25_HOME
        fdb.load_api(os.path.join(FB25_HOME, "lib", "libfbembed.so.2.5.9"))
    elif ods == 12:
        fdb.load_api(FB3_CLIENT)
    else:
        raise ValueError(f"Versione ODS {ods} non gestita (attese 11 o 12)")
    return fdb


def lib_path_for(ods):
    """LD_LIBRARY_PATH da dare al processo che apre l'archivio."""
    if ods == 11:
        return f"{FB25_HOME}/lib:{FB25_HOME}/compat"
    return ""
