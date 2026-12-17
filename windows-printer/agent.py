import json
import os
import subprocess
import tempfile
import time
import urllib.request
import urllib.error

API = "https://pfibkpwudwjhexxasbac.supabase.co/functions/v1/printer-agent"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_m9X_iP5BopnMH1JaJWuLZQ_gxK-QZVV"
TOKEN = os.environ.get("JANJAO_PRINTER_TOKEN", "")
PRINTER = os.environ.get("JANJAO_PRINTER_NAME", "ELGIN i8")
POLL_SECONDS = 5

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

def receipt(order):
    lines = [
        "          JANJAO BURGER",
        "          PEDIDO ONLINE",
        "--------------------------------",
        "Pedido: " + order["id"][:8],
        "Data: " + order.get("created_at", ""),
        "Cliente: " + order["customer_name"],
        "Telefone: " + order["customer_phone"],
        "Tipo: " + ("ENTREGA" if order["delivery_type"] == "delivery" else "RETIRADA"),
    ]
    if order.get("delivery_address"):
        lines.append("Endereco: " + order["delivery_address"])
    lines += ["--------------------------------", "ITENS"]
    for item in order["items"]:
        lines.append("%sx %s" % (item["quantity"], item["name"]))
        lines.append("   " + money(item["unit_price"] * item["quantity"]))
    lines += ["--------------------------------", "TOTAL: " + money(order["total"])]
    if order.get("notes"):
        lines += ["OBS: " + order["notes"]]
    lines += ["--------------------------------", "Confirmar pedido e pagamento", "", "", ""]
    return "\r\n".join(lines)

def print_text(text):
    with tempfile.NamedTemporaryFile("w", encoding="cp1252", errors="replace", suffix=".txt", delete=False) as f:
        f.write(text)
        path = f.name
    try:
        command = (
            "$p = Get-Content -LiteralPath '" + path.replace("'", "''") + "' -Raw; "
            "$p | Out-Printer -Name '" + PRINTER.replace("'", "''") + "'"
        )
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                       check=True, timeout=30, capture_output=True, text=True)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass

def main():
    print("Agente Janjao iniciado. Impressora: " + PRINTER)
    print("Conectando ao sistema de pedidos...")
    while True:
        try:
            result = api({"action": "claim"})
            order = result.get("order")
            if order:
                print("Imprimindo pedido " + order["id"][:8])
                try:
                    print_text(receipt(order))
                    api({"action": "complete", "order_id": order["id"]})
                    print("Pedido impresso.")
                except Exception as exc:
                    print("Falha ao imprimir:", exc)
                    api({"action": "failed", "order_id": order["id"]})
            else:
                time.sleep(POLL_SECONDS)
        except urllib.error.HTTPError as exc:
            print("Erro HTTP:", exc.code, exc.read().decode("utf-8", "replace"))
            time.sleep(15)
        except Exception as exc:
            print("Erro de conexão/impressão:", exc)
            time.sleep(15)

if __name__ == "__main__":
    main()
