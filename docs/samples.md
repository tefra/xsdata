---
title: XML standards tested with xsdata
description:
  Python dataclasses for NeTEx, SIRI, UBL, HL7 CDA, AUTOSAR, BPMN, MusicXML and other
  XML standards, generated with xsdata and tested with real documents.
---

# Samples

The [samples repository](https://github.com/tefra/xsdata-samples) has the schemas, the
generated models and real documents of these standards. Every commit of xsdata is tested
with them. Each folder also has the configuration, a good start for your own.

| Standard                                                                       | Used for                                                   |
| ------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| [AIXM](https://github.com/tefra/xsdata-samples/tree/main/aixm)                 | Aeronautical data                                          |
| [AUTOSAR](https://github.com/tefra/xsdata-samples/tree/main/autosar)           | Car software                                               |
| [BPMN](https://github.com/tefra/xsdata-samples/tree/main/bpmn)                 | Business processes                                         |
| [Crossref](https://github.com/tefra/xsdata-samples/tree/main/crossref)         | Metadata of publications                                   |
| [DATEX II](https://github.com/tefra/xsdata-samples/tree/main/datexii)          | Road traffic                                               |
| [Erasmus Without Paper](https://github.com/tefra/xsdata-samples/tree/main/ewp) | Student exchange                                           |
| [HL7 CDA](https://github.com/tefra/xsdata-samples/tree/main/cda)               | Clinical documents                                         |
| [IHE ITI](https://github.com/tefra/xsdata-samples/tree/main/ihe)               | Health record exchange, with SOAP                          |
| [IP-XACT](https://github.com/tefra/xsdata-samples/tree/main/ipxact)            | Chip design                                                |
| [MusicXML](https://github.com/tefra/xsdata-samples/tree/main/musicxml)         | Sheet music, from a DTD                                    |
| [NeTEx](https://github.com/tefra/xsdata-samples/tree/main/netex)               | Public transport timetables                                |
| [NF-e](https://github.com/tefra/xsdata-samples/tree/main/nfe)                  | Brazilian e-invoices                                       |
| [ReqIF](https://github.com/tefra/xsdata-samples/tree/main/reqif)               | Requirements                                               |
| [Sabre](https://github.com/tefra/xsdata-samples/tree/main/sabre)               | Flight search                                              |
| [SDMX-ML](https://github.com/tefra/xsdata-samples/tree/main/sdmx_ml)           | Statistical data                                           |
| [SIRI](https://github.com/tefra/xsdata-samples/tree/main/siri)                 | Real-time public transport, with SOAP                      |
| [UBL](https://github.com/tefra/xsdata-samples/tree/main/ubl)                   | Orders and invoices, see [the guide](guides/e_invoices.md) |

The repository has a few more, most of them came from bug reports.

## W3C XML Schema test suite

xsdata is also tested with the
[W3C XML Schema 1.1 test suite](https://github.com/w3c/xsdtests), more than 14,000 valid
test cases for XML and JSON. The test runner has its own
[repository](https://github.com/tefra/xsdata-w3c-tests).
