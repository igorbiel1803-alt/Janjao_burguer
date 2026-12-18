import ctypes
import json
import os
import textwrap
import time
import urllib.request
import urllib.error
from ctypes import wintypes

API = "https://pfibkpwudwjhexxasbac.supabase.co/functions/v1/printer-agent"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_m9X_iP5BopnMH1JaJWuLZQ_gxK-QZVV"
TOKEN = os.environ.get("JANJAO_PRINTER_TOKEN", "")
PRINTER = os.environ.get("JANJAO_PRINTER_NAME", "ELGIN i8")
POLL_SECONDS = 5
WIDTH = 48
CUT_COMMAND = b"\x1d\x56\x00"  # ESC/POS: corte total\nFEED_BEFORE_CUT = b"\n" * 12  # avanca mais papel antes do corte

if not TOKEN:
    raise SystemExit("Configure a variável JANJAO_PRINTER_TOKEN antes de iniciar.")

def api(payload):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(API, data=data, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + TOKEN,
        "apikey": SUPABASE_PUBLISHABLE_KEY,
    }, method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

def money(value):
    return ("R$ %.2f" % float(value)).replace(".", ",")

def wrap(label, value):
    prefix = label
    available = WIDTH - len(prefix)
    parts = textwrap.wrap(str(value), width=max(12, available)) or [""]
    return [prefix + parts[0]] + [(" " * len(prefix)) + p for p in parts[1:]]

def item_lines(item):
    name = "%sx %s" % (item["quantity"], item["name"])
    price = money(item["unit_price"] * item["quantity"])
    available = WIDTH - len(price) - 1
    parts = textwrap.wrap(name, width=available) or [""]
    rows = [parts[0].ljust(available) + " " + price]
    rows.extend(parts[1:])
    return rows

def customer_receipt_bytes(order):
    ESC = b"\x1b"
    out = bytearray()
    out += ESC + b"@" + ESC + b"t" + b"\x02"
    out += ESC + b"a" + b"\x01" + ESC + b"E" + b"\x01"
    out += b"JANJAO BURGER\r\n"
    out += ESC + b"E" + b"\x00" + b"COMPROVANTE DO CLIENTE\r\n"
    out += ESC + b"a" + b"\x00"
    rule = ("-" * WIDTH).encode("ascii") + b"\r\n"
    out += rule
    lines = []
    lines += wrap("Pedido: ", order["id"][:8])
    lines += wrap("Data: ", order.get("created_at", ""))
    lines += wrap("Cliente: ", order["customer_name"])
    lines += wrap("Telefone: ", order["customer_phone"])
    lines += wrap("Tipo: ", "ENTREGA" if order["delivery_type"] == "delivery" else "RETIRADA")
    if order.get("delivery_address"):
        lines += wrap("Endereco: ", order["delivery_address"])
    out += ("\r\n".join(lines) + "\r\n").encode("cp850", "replace")
    out += rule + ESC + b"E" + b"\x01" + b"ITENS\r\n" + ESC + b"E" + b"\x00"
    for item in order["items"]:
        out += ("\r\n".join(item_lines(item)) + "\r\n").encode("cp850", "replace")
    out += rule + ESC + b"E" + b"\x01"
    out += ("TOTAL: " + money(order["total"])).encode("cp850", "replace") + b"\r\n"
    out += ESC + b"E" + b"\x00"
    if order.get("notes"):
        out += ("\r\n".join(wrap("OBS: ", order["notes"])) + "\r\n").encode("cp850", "replace")
    out += rule + b"Obrigado pela preferencia!\r\n"
    out += FEED_BEFORE_CUT + CUT_COMMAND
    return bytes(out)

def kitchen_ticket_bytes(order):
    ESC = b"\x1b"
    out = bytearray()
    out += ESC + b"@" + ESC + b"t" + b"\x02"
    out += ESC + b"a" + b"\x01" + ESC + b"E" + b"\x01"
    out += b"JANJAO BURGER\r\nVIA DA COZINHA\r\n"
    out += ESC + b"E" + b"\x00" + ESC + b"a" + b"\x00"
    rule = ("-" * WIDTH).encode("ascii") + b"\r\n"
    out += rule
    lines = []
    lines += wrap("PEDIDO: #", order["id"][:8])
    lines += wrap("DATA: ", order.get("created_at", ""))
    lines += wrap("CLIENTE: ", order["customer_name"])
    lines += wrap("TIPO: ", "ENTREGA" if order["delivery_type"] == "delivery" else "RETIRADA")
    out += ("\r\n".join(lines) + "\r\n").encode("cp850", "replace")
    out += rule + ESC + b"E" + b"\x01" + b"ITENS PARA PREPARO\r\n" + ESC + b"E" + b"\x00"
    for item in order["items"]:
        out += (str(int(item["quantity"])) + "x " + str(item["name"]) + "\r\n").encode("cp850", "replace")
    if order.get("notes"):
        out += rule + ESC + b"E" + b"\x01" + b"OBSERVACOES\r\n" + ESC + b"E" + b"\x00"
        out += ("\r\n".join(wrap(" ", order["notes"])) + "\r\n").encode("cp850", "replace")
    out += rule + b"\r\n"
    out += FEED_BEFORE_CUT + CUT_COMMAND
    return bytes(out)

def print_raw(data):
    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
    handle = wintypes.HANDLE()
    if not winspool.OpenPrinterW(PRINTER, ctypes.byref(handle), None):
        raise ctypes.WinError(ctypes.get_last_error())

    class DOC_INFO_1W(ctypes.Structure):
        _fields_ = [
            ("pDocName", wintypes.LPWSTR),
            ("pOutputFile", wintypes.LPWSTR),
            ("pDatatype", wintypes.LPWSTR),
        ]

    doc = DOC_INFO_1W("Janjao Burguer - Pedido", None, "RAW")
    job = 0
    try:
        job = winspool.StartDocPrinterW(handle, 1, ctypes.byref(doc))
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        if not winspool.StartPagePrinter(handle):
            raise ctypes.WinError(ctypes.get_last_error())
        written = wintypes.DWORD()
        buffer = ctypes.create_string_buffer(data)
        if not winspool.WritePrinter(handle, buffer, len(data), ctypes.byref(written)):
            raise ctypes.WinError(ctypes.get_last_error())
        if written.value != len(data):
            raise RuntimeError("A impressora recebeu apenas parte do comprovante.")
        if not winspool.EndPagePrinter(handle):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        if job:
            winspool.EndDocPrinter(handle)
        winspool.ClosePrinter(handle)

def main():
    print("Agente Janjao iniciado. Impressora: " + PRINTER, flush=True)
    print("Formato do comprovante: bobina 80 mm.", flush=True)
    print("Corte automático ativado.", flush=True)
    print("Conectando ao sistema de pedidos...", flush=True)
    connected = False
    while True:
        try:
            result = api({"action": "claim"})
            if not connected:
                print("Conectado ao sistema. Aguardando pedidos...", flush=True)
                connected = True
            order = result.get("order")
            if order:
                print("Imprimindo pedido " + order["id"][:8], flush=True)
                try:
                    print_raw(customer_receipt_bytes(order))
                    print_raw(kitchen_ticket_bytes(order))
                    api({"action": "complete", "order_id": order["id"]})
                    print("Comprovante do cliente e via da cozinha impressos.", flush=True)
                except Exception as exc:
                    print("Falha ao imprimir:", exc, flush=True)
                    api({"action": "failed", "order_id": order["id"]})
            else:
                time.sleep(POLL_SECONDS)
        except urllib.error.HTTPError as exc:
            connected = False
            print("Conexão com o servidor falhou. Erro HTTP:", exc.code, exc.read().decode("utf-8", "replace"), flush=True)
            time.sleep(15)
        except Exception as exc:
            connected = False
            print("Erro de conexão/impressão:", exc, flush=True)
            time.sleep(15)

if __name__ == "__main__":
    main()
