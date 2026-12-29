---
title: Create EN 16931 e-invoices in Python with UBL
description:
  Generate typed python classes from the UBL 2.1 schemas, create an electronic invoice,
  and check it against the schema and the EN 16931 rules used by Peppol.
---

# E-invoices with UBL

The European standard for electronic invoices, EN 16931, has two XML formats. This guide
uses the first one, UBL 2.1. The other one is UN/CEFACT CII.

You generate python classes from the official schemas, fill in an invoice and check the
result.

## Generate the classes

```console
$ pip install "xsdata[cli,lxml]" saxonche
$ xsdata download https://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-Invoice-2.1.xsd -o schemas
$ xsdata generate schemas/docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-Invoice-2.1.xsd \
    --package invoice --structure-style single-package
```

All the classes are now in `invoice.py`. The file is big, UBL describes much more than a
normal invoice needs.

## Create an invoice

Amounts are `Decimal`, so nothing is lost to rounding.

```python
from decimal import Decimal
from pathlib import Path

import invoice as ubl
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.datatype import XmlDate


def vat():
    return ubl.TaxScheme(id=ubl.Id(value="VAT"))


def party(name, country, vat_number):
    code = ubl.IdentificationCode(value=country)
    return ubl.Party(
        postal_address=ubl.PostalAddress(country=ubl.Country(identification_code=code)),
        party_tax_scheme=[
            ubl.PartyTaxScheme(
                company_id=ubl.CompanyId(value=vat_number), tax_scheme=vat()
            )
        ],
        party_legal_entity=[
            ubl.PartyLegalEntity(registration_name=ubl.RegistrationName(value=name))
        ],
    )


def euro(clazz, amount):
    return clazz(value=Decimal(amount), currency_id="EUR")


line = ubl.InvoiceLine(
    id=ubl.Id(value="1"),
    invoiced_quantity=ubl.InvoicedQuantity(value=Decimal("10"), unit_code="C62"),
    line_extension_amount=euro(ubl.LineExtensionAmount, "100.00"),
    item=ubl.Item(
        name=ubl.Name(value="Cotter pin"),
        classified_tax_category=[
            ubl.ClassifiedTaxCategory(
                id=ubl.Id(value="S"),
                percent=ubl.Percent(value=Decimal("19")),
                tax_scheme=vat(),
            )
        ],
    ),
    price=ubl.Price(price_amount=euro(ubl.PriceAmount, "10.00")),
)

tax = ubl.TaxSubtotal(
    taxable_amount=euro(ubl.TaxableAmount, "100.00"),
    tax_amount=euro(ubl.TaxAmount, "19.00"),
    tax_category=ubl.TaxCategory(
        id=ubl.Id(value="S"),
        percent=ubl.Percent(value=Decimal("19")),
        tax_scheme=vat(),
    ),
)

invoice = ubl.Invoice(
    customization_id=ubl.CustomizationId(value="urn:cen.eu:en16931:2017"),
    id=ubl.Id(value="2026-001"),
    issue_date=ubl.IssueDate(value=XmlDate(2026, 1, 31)),
    due_date=ubl.DueDate(value=XmlDate(2026, 2, 28)),
    invoice_type_code=ubl.InvoiceTypeCode(value="380"),
    document_currency_code=ubl.DocumentCurrencyCode(value="EUR"),
    accounting_supplier_party=ubl.AccountingSupplierParty(
        party=party("Seller GmbH", "DE", "DE123456789")
    ),
    accounting_customer_party=ubl.AccountingCustomerParty(
        party=party("Buyer GmbH", "DE", "DE987654321")
    ),
    tax_total=[
        ubl.TaxTotal(tax_amount=euro(ubl.TaxAmount, "19.00"), tax_subtotal=[tax])
    ],
    legal_monetary_total=ubl.LegalMonetaryTotal(
        line_extension_amount=euro(ubl.LineExtensionAmount, "100.00"),
        tax_exclusive_amount=euro(ubl.TaxExclusiveAmount, "100.00"),
        tax_inclusive_amount=euro(ubl.TaxInclusiveAmount, "119.00"),
        payable_amount=euro(ubl.PayableAmount, "119.00"),
    ),
    invoice_line=[line],
)

UBL = "urn:oasis:names:specification:ubl:schema:xsd"
serializer = XmlSerializer(config=SerializerConfig(indent="  "))
xml = serializer.render(
    invoice,
    ns_map={
        None: f"{UBL}:Invoice-2",
        "cac": f"{UBL}:CommonAggregateComponents-2",
        "cbc": f"{UBL}:CommonBasicComponents-2",
    },
)
Path("invoice.xml").write_text(xml, encoding="utf-8")
```

- `380` is the code of a commercial invoice and `C62` the code of a piece.
- `S` is the standard VAT rate.
- `customization_id` names the rules the invoice follows. Peppol and the national
  formats have their own value.

## Check the schema

The schema finds missing and misplaced elements.

```python
from lxml import etree

schemas = "schemas/docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc"
schema = etree.XMLSchema(file=f"{schemas}/UBL-Invoice-2.1.xsd")
schema.assertValid(etree.parse("invoice.xml"))
```

## Check the business rules

An invoice that matches the schema can still be wrong, e.g. when the total isn't the sum
of the lines. The rules of the standard are published as Schematron files.

Download `en16931-ubl-<version>.zip` from the
[official releases](https://github.com/ConnectingEurope/eInvoicing-EN16931/releases) and
extract it. It has the rules as XSLT, which
[saxonche](https://pypi.org/project/saxonche/) can run:

```python
from lxml import etree
from saxonche import PySaxonProcessor

with PySaxonProcessor() as processor:
    rules = processor.new_xslt30_processor().compile_stylesheet(
        stylesheet_file="xslt/EN16931-UBL-validation.xslt"
    )
    report = rules.transform_to_string(source_file="invoice.xml")

for failure in etree.fromstring(report.encode()).iterfind(".//{*}failed-assert"):
    print(failure.get("id"), failure.findtext("{*}text").strip())
```

The invoice above prints nothing. With `120.00` as the total including tax, it prints
the rules `BR-CO-15` and `BR-CO-16`, and the schema check still passes.

Peppol and many countries add their own rules on top of these, and they change over
time. Check the ones your customers need, e.g.
[Peppol BIS Billing](https://docs.peppol.eu/poacc/billing/3.0/).

## Read an invoice

```python
from pathlib import Path

from invoice import Invoice
from xsdata.formats.dataclass.parsers import XmlParser

received = XmlParser().from_path(Path("invoice.xml"), Invoice)
print(received.id.value, received.legal_monetary_total.payable_amount.value)
# 2026-001 119.00
```

Invoices from others come from outside, see
[parsing untrusted documents](../security.md#parsing-untrusted-documents).
