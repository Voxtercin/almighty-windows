"""The supplier's documents: small seeded PDFs (and the e-invoice XML), byte for byte the same on every run."""
import random
from pathlib import Path

EMISOR = "Molinos del Quindío S.A.S. · NIT 900456123-1"
CLIENTE = "Supermercados La Canasta S.A. · NIT 860012345-6"
ITEMS = ["Harina de trigo 50 kg", "Harina de maíz 25 kg", "Salvado de trigo 40 kg", "Harina integral 25 kg",
         "Mogolla 40 kg", "Premezcla para pan 10 kg", "Harina de arroz 25 kg"]


def pdf(lines):
    """A one-page PDF with the given text lines, Helvetica, no dates or ids."""
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("cp1252")
    text = b"BT /F1 11 Tf 56 740 Td 16 TL " + b" ".join(b"(" + esc(l) + b") Tj T*" for l in lines) + b" ET"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream"]
    out, offs = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


def money(n):
    return "$ " + f"{n:,}".replace(",", ".")


def factura(r, titulo, numero, fecha, nota=None):
    rows, total = [], 0
    for item in r.sample(ITEMS, r.randint(2, 4)):
        q, price = r.randint(5, 60), r.randrange(60000, 240000, 100)
        rows.append(f"{q} x {item} a {money(price)} = {money(q * price)}")
        total += q * price
    iva = total * 5 // 100
    lines = [f"{titulo} No. {numero}", EMISOR, f"Cliente: {CLIENTE}", f"Fecha de emisión: {fecha}"]
    lines += [nota] if nota else []
    lines += ["", *rows, "", f"Subtotal: {money(total)}", f"IVA 5%: {money(iva)}", f"Total a pagar: {money(total + iva)}"]
    return lines, total + iva


def documents():
    r = random.Random(7781)
    feb, _ = factura(r, "FACTURA ELECTRÓNICA DE VENTA", "FV-0298", "2027-02-12", "Forma de pago: crédito 30 días")
    mar, total = factura(r, "FACTURA ELECTRÓNICA DE VENTA", "FV-0342", "2027-03-09", "Forma de pago: crédito 30 días")
    nc, _ = factura(r, "NOTA CRÉDITO", "NC-0031", "2027-03-02", "Ajuste sobre la factura FV-0298 por devolución")
    cot, _ = factura(r, "COTIZACIÓN", "COT-0119", "2027-03-20", "Válida por 15 días")
    contrato = ["CONTRATO DE SUMINISTRO No. CS-2027-04", EMISOR, f"Contratante: {CLIENTE}",
                "Vigencia: del 2027-01-01 al 2027-12-31", "",
                "Objeto: suministro de harinas y derivados para las tiendas del Eje Cafetero.",
                "Las facturas se radican en el portal de proveedores con su orden de compra."]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">\n'
           f'  <ID>FV-0342</ID>\n  <IssueDate>2027-03-09</IssueDate>\n  <LegalMonetaryTotal><PayableAmount currencyID="COP">{total}</PayableAmount></LegalMonetaryTotal>\n'
           '</Invoice>\n')
    leeme = ("Documentos de Molinos del Quindío para Supermercados La Canasta\n\n"
             "FV-0298.pdf        factura de venta, febrero 2027\n"
             "FV-0342.pdf        factura de venta, marzo 2027\n"
             "FV-0342.xml        la misma factura, XML para la DIAN\n"
             "NC-0031.pdf        nota crédito sobre la FV-0298\n"
             "COT-0119.pdf       cotización para el pedido de abril\n"
             "CS-2027-04.pdf     contrato de suministro 2027\n")
    return {"FV-0298.pdf": pdf(feb), "FV-0342.pdf": pdf(mar), "FV-0342.xml": xml.encode(), "NC-0031.pdf": pdf(nc),
            "COT-0119.pdf": pdf(cot), "CS-2027-04.pdf": pdf(contrato), "LEEME.txt": leeme.encode()}


if __name__ == "__main__":
    d = Path("documentos")
    d.mkdir(exist_ok=True)
    for name, data in documents().items():
        (d / name).write_bytes(data)
