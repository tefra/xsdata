## 27.1 (2027-01-01)

**Breaking changes, after generating the models again**

- Require compound fields and single options of a choice when the schema requires them
  ([#1357](https://github.com/tefra/xsdata/pull/1357),
  [#1360](https://github.com/tefra/xsdata/pull/1360),
  [#1375](https://github.com/tefra/xsdata/pull/1375))
- With `--compound-fields`, merge elements that repeat or can come in any order, like
  `(a,b?)*`, into one compound field that keeps their order. Some fields get a new name,
  and single values can become lists
  ([#1357](https://github.com/tefra/xsdata/pull/1357),
  [#1359](https://github.com/tefra/xsdata/pull/1359),
  [#1360](https://github.com/tefra/xsdata/pull/1360),
  [#1444](https://github.com/tefra/xsdata/pull/1444))
- Only accept the options a restricted class allows in its compound fields, and use its
  narrower types ([#1363](https://github.com/tefra/xsdata/pull/1363),
  [#1374](https://github.com/tefra/xsdata/pull/1374),
  [#1380](https://github.com/tefra/xsdata/pull/1380))
- Generate a wrapper class for each list in a compound field with several lists
  ([#1379](https://github.com/tefra/xsdata/pull/1379))
- Generate lists and optional fields for the `*`, `+` and `?` of DTD groups
  ([#1369](https://github.com/tefra/xsdata/pull/1369))
- Move classes that extend one of their outer classes to the top level, and keep the
  class of required elements with a default
  ([#1358](https://github.com/tefra/xsdata/pull/1358))
- Use the safe prefix of `ConstantName` for enum members, not the one of `FieldName`
  ([#1389](https://github.com/tefra/xsdata/pull/1389))
- Generate numbers for enumeration members and fixed values in any spelling, like `02`
  or `1267.43233E12`, they were strings. They are written in the usual form, `02` as `2`
  ([#1488](https://github.com/tefra/xsdata/pull/1488))
- Rename generated wrapper fields after the wrapper element, and clashing classes in
  package exports ([#1282](https://github.com/tefra/xsdata/pull/1282),
  [#1296](https://github.com/tefra/xsdata/pull/1296),
  [#1297](https://github.com/tefra/xsdata/pull/1297))
- Generate `None` in more type hints of the types used by nillable elements, and typed
  objects in mixed type extensions ([#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1349](https://github.com/tefra/xsdata/pull/1349))
- Generate RPC responses named after the operation, `QName` SOAP fault codes, optional
  headers in responses that can have faults, and `object | None` for the fault `detail`
  if the WSDL declares no faults. The services of multiple WSDLs get their own namespace
  ([#1306](https://github.com/tefra/xsdata/pull/1306),
  [#1310](https://github.com/tefra/xsdata/pull/1310),
  [#1311](https://github.com/tefra/xsdata/pull/1311),
  [#1465](https://github.com/tefra/xsdata/pull/1465),
  [#1472](https://github.com/tefra/xsdata/pull/1472))
- Generate the unnamed types of a group once, as top level classes named after the
  group, and rename the unnamed enumerations in unions and lists. With
  `--unnest-classes`, use the base class in place of classes that add nothing to it
  ([#1341](https://github.com/tefra/xsdata/pull/1341),
  [#1483](https://github.com/tefra/xsdata/pull/1483))
- Order the fields to fit all the branches of a choice, the XML could have the wrong
  order. It also changes the `repr`, the JSON output and the names of some compound
  fields ([#1426](https://github.com/tefra/xsdata/pull/1426),
  [#1444](https://github.com/tefra/xsdata/pull/1444))
- Keep all the classes when namespaces share a package. With the `namespaces` and
  `namespace-clusters` structures, the import paths change for namespaces that start
  with `https://` or have a dot after the domain, add a package substitution to keep the
  old ones ([#1427](https://github.com/tefra/xsdata/pull/1427),
  [#1428](https://github.com/tefra/xsdata/pull/1428))
- Stop when two classes in a module or package have the same name, or when types from
  different modules depend on each other, add a class substitution or use
  `--structure-style clusters` ([#1427](https://github.com/tefra/xsdata/pull/1427),
  [#1430](https://github.com/tefra/xsdata/pull/1430))
- Keep the schema name of classes like `Any`, `Decimal` and `Union`, they were
  `AnyType`, `DecimalType` and `UnionType`, and rename fields named `bytes`, `tuple` and
  `dataclass`. `from models import *` can now hide your own `Any` or `Decimal`
  ([#1477](https://github.com/tefra/xsdata/pull/1477))
- Generate patterns as Python regular expressions that match the whole value
  ([#1410](https://github.com/tefra/xsdata/pull/1410))
- Generate booleans with the pattern `true|false` as `bool`, not `str`, and unions of
  enumerations and lists of them as lists
  ([#1471](https://github.com/tefra/xsdata/pull/1471),
  [#1482](https://github.com/tefra/xsdata/pull/1482))
- Support `xs:alternative` types on global elements. Elements without their own type get
  all the fields as optional, and don't extend the alternatives any more
  ([#1474](https://github.com/tefra/xsdata/pull/1474))
- Generate `xs:openContent` as a list, together with the declared elements if compound
  fields are on, and leave the `any_element` field out of types that can't have elements
  ([#1471](https://github.com/tefra/xsdata/pull/1471),
  [#1474](https://github.com/tefra/xsdata/pull/1474),
  [#1475](https://github.com/tefra/xsdata/pull/1475))
- Support DTDs that declare their namespace on the root element. Documents without the
  `xmlns` need `load_dtd=True` with lxml
  ([#1450](https://github.com/tefra/xsdata/pull/1450))
- Read back the XML and JSON samples the models were made from. `str | int` becomes
  `str`, and for XML `str | B` becomes `B` with the text in `value`. Some required
  fields become optional ([#1415](https://github.com/tefra/xsdata/pull/1415),
  [#1424](https://github.com/tefra/xsdata/pull/1424))

**Breaking changes, when running xsdata**

- Replace `--ignore-patterns` with `--ignore-restrictions`, in a config file set
  `IgnoreRestrictions` by hand ([#1411](https://github.com/tefra/xsdata/pull/1411))
- Stop on broken config files, invalid substitutions and a `--config` path that doesn't
  exist, and warn about unknown options
  ([#1425](https://github.com/tefra/xsdata/pull/1425),
  [#1455](https://github.com/tefra/xsdata/pull/1455))
- Replace the date of `--include-header` with a hash of the generated code
  ([#1457](https://github.com/tefra/xsdata/pull/1457))
- Add the query of the URL to the names of downloaded files, `Service.svc?wsdl` is saved
  as `Service_wsdl.svc` ([#1443](https://github.com/tefra/xsdata/pull/1443))

**Breaking changes, when parsing and writing**

- Parse nil elements with a class type as empty objects, with a default as `None`, and
  in wildcards as `AnyElement` without text. Parse empty nillable strings as `""`, not
  `None`, and leave out absent optional nillable elements when writing
  ([#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1349](https://github.com/tefra/xsdata/pull/1349),
  [#1378](https://github.com/tefra/xsdata/pull/1378),
  [#1471](https://github.com/tefra/xsdata/pull/1471),
  [#1476](https://github.com/tefra/xsdata/pull/1476),
  [#1480](https://github.com/tefra/xsdata/pull/1480))
- Parse untyped elements of a compound field as `AnyElement` or `DerivedElement` if
  another option has the same python type
  ([#1376](https://github.com/tefra/xsdata/pull/1376))
- Keep attributes only in their own field or in `any_attributes`, not also in the
  `attributes` of the wildcard value
  ([#1377](https://github.com/tefra/xsdata/pull/1377))
- Reject XML elements that don't match their fixed value
  ([#1344](https://github.com/tefra/xsdata/pull/1344))
- Compare dates and times on the timeline, values with and without a timezone are never
  equal ([#1307](https://github.com/tefra/xsdata/pull/1307),
  [#1342](https://github.com/tefra/xsdata/pull/1342))
- Expand unprefixed `xsi:type` values in wildcard attributes to `{uri}name`
  ([#1347](https://github.com/tefra/xsdata/pull/1347))
- Raise a `ParserError` for broken XML and external entities with lxml, and for failed
  XML inclusions. Set `recover=True` to read broken XML like before
  ([#1438](https://github.com/tefra/xsdata/pull/1438))
- Raise a `ParserError` for missing required elements and attributes, not a `TypeError`,
  and for unknown elements inside simple elements, not an `XmlContextError`
  ([#1439](https://github.com/tefra/xsdata/pull/1439),
  [#1451](https://github.com/tefra/xsdata/pull/1451))
- Raise a `SerializerError` for objects that match none of the choices of a compound
  field ([#1442](https://github.com/tefra/xsdata/pull/1442))
- Check the attributes of simple and wrapper elements too with
  `fail_on_unknown_attributes` ([#1439](https://github.com/tefra/xsdata/pull/1439))
- Resolve `##other` and `##targetNamespace` against the schema that declares them, and
  don't match names without a namespace with `##other`
  ([#1440](https://github.com/tefra/xsdata/pull/1440),
  [#1442](https://github.com/tefra/xsdata/pull/1442))
- Keep the `xsi:type` of simple values in wildcards in `DerivedElement.type`, and write
  untyped floats as `xs:double` ([#1480](https://github.com/tefra/xsdata/pull/1480),
  [#1482](https://github.com/tefra/xsdata/pull/1482))
- Match the `type` of derived values in JSON with the class of the field, also at the
  root, and find wrapped fields only by their wrapper
  ([#1433](https://github.com/tefra/xsdata/pull/1433),
  [#1452](https://github.com/tefra/xsdata/pull/1452),
  [#1484](https://github.com/tefra/xsdata/pull/1484))
- Wait 30 seconds for SOAP responses by default, it was 2
  ([#1423](https://github.com/tefra/xsdata/pull/1423))

**Breaking changes, for custom code and plugins**

- Write XML without events, custom serializers and writers have to change their
  `convert_*`, `generate` and `write` methods, and `XmlWriterEvent` is gone
  ([#1368](https://github.com/tefra/xsdata/pull/1368))
- Set `ParserConfig.class_factory` to `None` by default and remove
  `default_class_factory`, call `clazz(**params)` in custom factories instead
  ([#1362](https://github.com/tefra/xsdata/pull/1362))
- Remove `RecordParser`, `ContainerInterface`, `package_path`, `module_path`,
  `evaluate_attribute`, `SchemaParser.start_schema` and
  `XmlMetaBuilder.find_declared_class`, and rename the `ruff.toml` of the generated code
  to `generated.toml` ([#1387](https://github.com/tefra/xsdata/pull/1387),
  [#1388](https://github.com/tefra/xsdata/pull/1388),
  [#1398](https://github.com/tefra/xsdata/pull/1398),
  [#1467](https://github.com/tefra/xsdata/pull/1467),
  [#1468](https://github.com/tefra/xsdata/pull/1468),
  [#1470](https://github.com/tefra/xsdata/pull/1470))
- Reject unknown arguments in `XmlVar` and `XmlMeta`
  ([#1388](https://github.com/tefra/xsdata/pull/1388))
- Copy the codegen models with `clone()`, not `deepcopy`, and add `clone_nested()` to
  your own models with nested ones ([#1383](https://github.com/tefra/xsdata/pull/1383))
- Require lxml 6.2.1 and ruff 0.13. Upgrade lxml also if you install it without the
  `lxml` extra, older versions can crash Python or read local files
  ([#1283](https://github.com/tefra/xsdata/pull/1283),
  [#1394](https://github.com/tefra/xsdata/pull/1394),
  [#1438](https://github.com/tefra/xsdata/pull/1438))
- Change the arguments of `AbstractGenerator.render_header`,
  `DataclassGenerator.validate_imports`, `ClassUtils.find_nested` and
  `ClassContainer.find_inner`, and use compiled patterns as the keys of
  `Filters.substitutions` ([#1434](https://github.com/tefra/xsdata/pull/1434),
  [#1454](https://github.com/tefra/xsdata/pull/1454),
  [#1457](https://github.com/tefra/xsdata/pull/1457),
  [#1462](https://github.com/tefra/xsdata/pull/1462))
- Raise `CodegenError` in `GeneratorConfig.read`, not `ParserError`
  ([#1425](https://github.com/tefra/xsdata/pull/1425))
- Make the SOAP `Client` generic, strict type checks need `Client[Any]` or the type of
  the service ([#1423](https://github.com/tefra/xsdata/pull/1423))

**Features**

- Support SOAP 1.2 bindings in the code generator and the client
  ([#1294](https://github.com/tefra/xsdata/pull/1294))
- Accept multiple sources in the generate command
  ([#1315](https://github.com/tefra/xsdata/pull/1315))
- Load the files a DTD includes, and support DTDs in the download command
  ([#1370](https://github.com/tefra/xsdata/pull/1370),
  [#1394](https://github.com/tefra/xsdata/pull/1394))
- Add the `fail_on_unexpected_root` parser option
  ([#1290](https://github.com/tefra/xsdata/pull/1290),
  [#1393](https://github.com/tefra/xsdata/pull/1393))
- Add the `globalns` parser option ([#1390](https://github.com/tefra/xsdata/pull/1390),
  [#1391](https://github.com/tefra/xsdata/pull/1391))
- Let plugins create the parsed models with `ClassType.create`
  ([#1362](https://github.com/tefra/xsdata/pull/1362))
- Support `NewType` annotations in dataclass bindings
  ([#1249](https://github.com/tefra/xsdata/pull/1249))
- Add `xsdata.bindings` to import the parsers, serializers and their configs from one
  place ([#1486](https://github.com/tefra/xsdata/pull/1486))
- Read the records of big documents one by one with `iterparse`
  ([#1423](https://github.com/tefra/xsdata/pull/1423))
- Add `username_token` for WS-Security headers, and return the type of the response from
  `Client.send` ([#1423](https://github.com/tefra/xsdata/pull/1423))
- Add the `on_skip` parser option to report the unknown content the parser skips
  ([#1456](https://github.com/tefra/xsdata/pull/1456))
- Add the `recover` and `huge_tree` parser options for lxml
  ([#1438](https://github.com/tefra/xsdata/pull/1438))
- Generate `id` and `idref` metadata for `xs:ID`, `xs:IDREF` and `xs:IDREFS` fields
  ([#1405](https://github.com/tefra/xsdata/pull/1405))
- Read and download WSDL files that are split in parts
  ([#1443](https://github.com/tefra/xsdata/pull/1443))
- Support policy references, multipart responses, the W3C SOAP 1.2 transport, and
  headers and fault details the WSDL doesn't declare
  ([#1465](https://github.com/tefra/xsdata/pull/1465),
  [#1472](https://github.com/tefra/xsdata/pull/1472))

**Improvements**

- Count min and max occurs from every place of an element in the schema
  ([#1357](https://github.com/tefra/xsdata/pull/1357),
  [#1360](https://github.com/tefra/xsdata/pull/1360))
- Keep nil elements and their attributes, and accept all `xsi:nil` boolean values
  ([#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1349](https://github.com/tefra/xsdata/pull/1349),
  [#1378](https://github.com/tefra/xsdata/pull/1378))
- Keep the attributes and children of untyped elements
  ([#1377](https://github.com/tefra/xsdata/pull/1377))
- Generate the right types for nested unions and lists, untyped elements and
  `xs:anyType` extensions ([#1295](https://github.com/tefra/xsdata/pull/1295),
  [#1339](https://github.com/tefra/xsdata/pull/1339),
  [#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1357](https://github.com/tefra/xsdata/pull/1357))
- Compile schemas without a target namespace once for each namespace that includes them
  ([#1279](https://github.com/tefra/xsdata/pull/1279),
  [#1281](https://github.com/tefra/xsdata/pull/1281))
- Follow the XML rules for dates, numbers and enums
  ([#1271](https://github.com/tefra/xsdata/pull/1271),
  [#1272](https://github.com/tefra/xsdata/pull/1272),
  [#1304](https://github.com/tefra/xsdata/pull/1304),
  [#1305](https://github.com/tefra/xsdata/pull/1305),
  [#1314](https://github.com/tefra/xsdata/pull/1314))
- Skip plain HTTP bindings, and reject WSDL 2.0 with a clear error
  ([#1310](https://github.com/tefra/xsdata/pull/1310),
  [#1356](https://github.com/tefra/xsdata/pull/1356))
- Raise a clear error for JSON objects in plain fields
  ([#1367](https://github.com/tefra/xsdata/pull/1367))
- Apply more ruff rules to generated code
  ([#1283](https://github.com/tefra/xsdata/pull/1283))
- Add the line number to parser errors, and name the missing elements and attributes
  ([#1406](https://github.com/tefra/xsdata/pull/1406),
  [#1451](https://github.com/tefra/xsdata/pull/1451))
- Keep paragraphs, lists and html readable in docstrings
  ([#1421](https://github.com/tefra/xsdata/pull/1421))
- Explain how to fix circular dependencies, and delete the files of the failed run
  ([#1422](https://github.com/tefra/xsdata/pull/1422))
- Warn when a schema needs compound fields and they are off
  ([#1444](https://github.com/tefra/xsdata/pull/1444))
- Leave the files xsdata didn't generate alone, and use the ruff installed with xsdata
  ([#1436](https://github.com/tefra/xsdata/pull/1436),
  [#1454](https://github.com/tefra/xsdata/pull/1454))
- Reload the sources of `--cache` when a local file changes
  ([#1457](https://github.com/tefra/xsdata/pull/1457))
- Skip needless duplicate type warnings, and show the warnings when a command fails
  ([#1407](https://github.com/tefra/xsdata/pull/1407),
  [#1470](https://github.com/tefra/xsdata/pull/1470))
- Recognize schemas, WSDLs and samples with an unknown file extension
  ([#1424](https://github.com/tefra/xsdata/pull/1424))
- Parse text streams with lxml ([#1419](https://github.com/tefra/xsdata/pull/1419))
- Write characters the encoding doesn't have as references with the native writer
  ([#1480](https://github.com/tefra/xsdata/pull/1480))
- Keep the type of binary values in the `PycodeSerializer`
  ([#1481](https://github.com/tefra/xsdata/pull/1481))

**Fixes**

- Keep text, whitespace, carriage returns and typed values that were lost or changed,
  also in fields that take a class or a simple type, and with internal entities in lxml
  ([#1293](https://github.com/tefra/xsdata/pull/1293),
  [#1325](https://github.com/tefra/xsdata/pull/1325),
  [#1340](https://github.com/tefra/xsdata/pull/1340),
  [#1346](https://github.com/tefra/xsdata/pull/1346),
  [#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1350](https://github.com/tefra/xsdata/pull/1350),
  [#1381](https://github.com/tefra/xsdata/pull/1381),
  [#1415](https://github.com/tefra/xsdata/pull/1415),
  [#1416](https://github.com/tefra/xsdata/pull/1416),
  [#1417](https://github.com/tefra/xsdata/pull/1417),
  [#1438](https://github.com/tefra/xsdata/pull/1438),
  [#1439](https://github.com/tefra/xsdata/pull/1439))
- Keep the namespaces of attributes, QName values and wrapper and union elements
  ([#1286](https://github.com/tefra/xsdata/pull/1286),
  [#1301](https://github.com/tefra/xsdata/pull/1301),
  [#1329](https://github.com/tefra/xsdata/pull/1329),
  [#1343](https://github.com/tefra/xsdata/pull/1343))
- Keep the schema defaults of compound fields, empty elements and DTD attributes
  ([#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1357](https://github.com/tefra/xsdata/pull/1357),
  [#1358](https://github.com/tefra/xsdata/pull/1358))
- Keep nillable elements of simple types, and skip the text field in mixed content
  choices ([#1318](https://github.com/tefra/xsdata/pull/1318),
  [#1345](https://github.com/tefra/xsdata/pull/1345))
- Keep fields that types nested in their base type inherit
  ([#1358](https://github.com/tefra/xsdata/pull/1358))
- Bind falsy values and empty content to union fields and enums
  ([#1309](https://github.com/tefra/xsdata/pull/1309),
  [#1317](https://github.com/tefra/xsdata/pull/1317))
- Bind and write the values of compound and wrapped fields to the right element
  ([#1357](https://github.com/tefra/xsdata/pull/1357))
- Write empty and single `xs:list` values that were dropped or failed
  ([#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1348](https://github.com/tefra/xsdata/pull/1348),
  [#1352](https://github.com/tefra/xsdata/pull/1352),
  [#1355](https://github.com/tefra/xsdata/pull/1355),
  [#1379](https://github.com/tefra/xsdata/pull/1379))
- Resolve elements and types with the same name
  ([#1298](https://github.com/tefra/xsdata/pull/1298))
- Stop merging unrelated choices into one field, and fix the `--cache` option for WSDLs
  ([#1356](https://github.com/tefra/xsdata/pull/1356),
  [#1365](https://github.com/tefra/xsdata/pull/1365))
- Fix WSDL message namespaces, SOAP headers, import aliases and the client parser config
  ([#1308](https://github.com/tefra/xsdata/pull/1308),
  [#1311](https://github.com/tefra/xsdata/pull/1311),
  [#1321](https://github.com/tefra/xsdata/pull/1321))
- Fix JSON, frozen and slots round trips, and `PycodeSerializer` output with `datetime`
  values ([#1316](https://github.com/tefra/xsdata/pull/1316),
  [#1347](https://github.com/tefra/xsdata/pull/1347),
  [#1364](https://github.com/tefra/xsdata/pull/1364))
- Keep the timezone in `XmlTime.now` and `XmlTime.utcnow`, and make `XmlPeriod` hashable
  ([#1330](https://github.com/tefra/xsdata/pull/1330),
  [#1384](https://github.com/tefra/xsdata/pull/1384))
- Pick the right class when JSON candidates tie or `models_package` has similarly named
  siblings ([#1276](https://github.com/tefra/xsdata/pull/1276),
  [#1287](https://github.com/tefra/xsdata/pull/1287))
- Support groups that lead back to each other, and use the right nested class when names
  repeat ([#1432](https://github.com/tefra/xsdata/pull/1432),
  [#1434](https://github.com/tefra/xsdata/pull/1434),
  [#1483](https://github.com/tefra/xsdata/pull/1483))
- Follow the right schema with overrides and redefines: the outermost one wins, and the
  defaults come from the schema that has the type. Ignore `schema` tags in the
  documentation ([#1412](https://github.com/tefra/xsdata/pull/1412),
  [#1470](https://github.com/tefra/xsdata/pull/1470),
  [#1478](https://github.com/tefra/xsdata/pull/1478))
- Fix generated code that failed when names clash with a field or an import, or when
  `xs:alternative` types are unnamed
  ([#1414](https://github.com/tefra/xsdata/pull/1414),
  [#1475](https://github.com/tefra/xsdata/pull/1475),
  [#1477](https://github.com/tefra/xsdata/pull/1477))
- Keep the whole default when only a part is an enum value
  ([#1459](https://github.com/tefra/xsdata/pull/1459))
- Merge the restrictions of union members, the metadata rejected valid values
  ([#1409](https://github.com/tefra/xsdata/pull/1409))
- Ignore the declared encoding when parsing a string
  ([#1418](https://github.com/tefra/xsdata/pull/1418))
- Find relative XML inclusions with the native parser
  ([#1420](https://github.com/tefra/xsdata/pull/1420))
- Keep the metadata of a class apart for each parent namespace
  ([#1433](https://github.com/tefra/xsdata/pull/1433))
- Find all the classes when threads share a context
  ([#1453](https://github.com/tefra/xsdata/pull/1453))
- Point all imports to the downloaded files
  ([#1395](https://github.com/tefra/xsdata/pull/1395),
  [#1443](https://github.com/tefra/xsdata/pull/1443))
- Work without lxml when all imports are lazy in Python 3.15
  ([#1404](https://github.com/tefra/xsdata/pull/1404))

**Performance**

27.1 against 26.12 on the [samples](https://github.com/tefra/xsdata-samples), with the
models each version generates:

|               | Typical     | Range                                       |
| ------------- | ----------- | ------------------------------------------- |
| Parse XML     | 1.4x faster | 1.2x to 11x, the most with big enumerations |
| Write XML     | 1.8x faster | 1.3x to 3x                                  |
| Parse JSON    | 4.3x faster | 1.8x to 54x                                 |
| Write JSON    | 2.8x faster | 1.7x to 4x                                  |
| Generate code | 1.2x faster | about the same to 9.7x                      |

- Speed up XML and JSON parsing and serializing
  ([#1273](https://github.com/tefra/xsdata/pull/1273),
  [#1275](https://github.com/tefra/xsdata/pull/1275),
  [#1285](https://github.com/tefra/xsdata/pull/1285),
  [#1288](https://github.com/tefra/xsdata/pull/1288),
  [#1319](https://github.com/tefra/xsdata/pull/1319),
  [#1323](https://github.com/tefra/xsdata/pull/1323),
  [#1331](https://github.com/tefra/xsdata/pull/1331),
  [#1332](https://github.com/tefra/xsdata/pull/1332),
  [#1333](https://github.com/tefra/xsdata/pull/1333),
  [#1334](https://github.com/tefra/xsdata/pull/1334),
  [#1335](https://github.com/tefra/xsdata/pull/1335),
  [#1336](https://github.com/tefra/xsdata/pull/1336),
  [#1337](https://github.com/tefra/xsdata/pull/1337),
  [#1357](https://github.com/tefra/xsdata/pull/1357),
  [#1368](https://github.com/tefra/xsdata/pull/1368),
  [#1431](https://github.com/tefra/xsdata/pull/1431),
  [#1463](https://github.com/tefra/xsdata/pull/1463),
  [#1466](https://github.com/tefra/xsdata/pull/1466),
  [#1467](https://github.com/tefra/xsdata/pull/1467),
  [#1469](https://github.com/tefra/xsdata/pull/1469))
- Speed up the code generator ([#1313](https://github.com/tefra/xsdata/pull/1313),
  [#1324](https://github.com/tefra/xsdata/pull/1324),
  [#1326](https://github.com/tefra/xsdata/pull/1326),
  [#1328](https://github.com/tefra/xsdata/pull/1328),
  [#1366](https://github.com/tefra/xsdata/pull/1366),
  [#1373](https://github.com/tefra/xsdata/pull/1373),
  [#1382](https://github.com/tefra/xsdata/pull/1382),
  [#1383](https://github.com/tefra/xsdata/pull/1383),
  [#1385](https://github.com/tefra/xsdata/pull/1385),
  [#1386](https://github.com/tefra/xsdata/pull/1386),
  [#1387](https://github.com/tefra/xsdata/pull/1387),
  [#1396](https://github.com/tefra/xsdata/pull/1396),
  [#1462](https://github.com/tefra/xsdata/pull/1462),
  [#1483](https://github.com/tefra/xsdata/pull/1483))

## 26.12 (2026-12-13)

**Security**

- Refuse to write downloaded schemas outside the output directory
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Validate module and type names in generated imports
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Reject invalid XML attribute names in the serializer
  ([#1258](https://github.com/tefra/xsdata/pull/1258))
- Limit XML element depth to 256 in the native parser
  ([GHSA-g7h9-vrv6-3pxw](https://github.com/tefra/xsdata/security/advisories/GHSA-g7h9-vrv6-3pxw))

**Fixes**

- Reject signs and whitespace in fixed-width date/time fields
  ([#1257](https://github.com/tefra/xsdata/pull/1257))
- Split choice branches only below the shared choice
  ([#1216](https://github.com/tefra/xsdata/pull/1216))
- Pass child tails only to mixed content parents
  ([#1260](https://github.com/tefra/xsdata/pull/1260))
- Move partial escapes to the next wrapped line
  ([#1253](https://github.com/tefra/xsdata/pull/1253))
- Serialize float subclasses as numeric literals
  ([#1254](https://github.com/tefra/xsdata/pull/1254))
- Match primitive subclasses to their base type in compound fields
  ([#1261](https://github.com/tefra/xsdata/pull/1261))
- Require ASCII digits in the year and fractional seconds
  ([#1262](https://github.com/tefra/xsdata/pull/1262))
- Reject timezone offsets outside -14:00..+14:00
  ([#1264](https://github.com/tefra/xsdata/pull/1264))
- Require ASCII digits and a dot in xs:duration
  ([#1265](https://github.com/tefra/xsdata/pull/1265))
- Reject an empty fraction and strip whitespace around xs:duration values
  ([#1267](https://github.com/tefra/xsdata/pull/1267))

## 26.11.1 (2026-11-27)

**Security**

- Escape QNames, WSDL service constants and patterns in generated code
  ([GHSA-cx95-gjrm-h7hh](https://github.com/tefra/xsdata/security/advisories/GHSA-cx95-gjrm-h7hh))

## 26.11 (2026-11-26)

**Security**

- Escape schema values in generated code
  ([GHSA-vg6j-22r4-h39g](https://github.com/tefra/xsdata/security/advisories/GHSA-vg6j-22r4-h39g))

**Fixes**

- Remove artificial defaults from text nodes
  ([#1240](https://github.com/tefra/xsdata/pull/1240))
- Accept nil values in nillable type hints
  ([#1244](https://github.com/tefra/xsdata/pull/1244))
- Alias imports that clash with inner class names
  ([#1244](https://github.com/tefra/xsdata/pull/1244))
- Bind the schema default of empty optional elements
  ([#1244](https://github.com/tefra/xsdata/pull/1244))

**Features**

- Generate StrEnum and IntEnum for typed enumerations
  ([#1242](https://github.com/tefra/xsdata/pull/1242))
- Add @generated marker to the codegen header
  ([#1243](https://github.com/tefra/xsdata/pull/1243))
- Add Python 3.15 support ([#1241](https://github.com/tefra/xsdata/pull/1241))

**Deprecations**

- Removed Python 3.10 support ([#1241](https://github.com/tefra/xsdata/pull/1241))

## 26.10 (2026-10-16)

**Security**

- Disable external entity resolution in LxmlEventHandler by default
  ([#1228](https://github.com/tefra/xsdata/pull/1228))

**Fixes**

- Fix wrapper binding when collection item element name is reused
  ([#1224](https://github.com/tefra/xsdata/pull/1224))
- Fix KeyError in is_binding_model when models_package is not set
  ([#1219](https://github.com/tefra/xsdata/pull/1219))
- Validate calendar date in XmlDate.from_string
  ([#1227](https://github.com/tefra/xsdata/pull/1227))
- Add charset to the SOAP client content-type header
  ([#1231](https://github.com/tefra/xsdata/pull/1231))
- Skip xsi:nil for a present instance of a type without content
  ([#1234](https://github.com/tefra/xsdata/pull/1234))
- Skip None text when binding wildcard list elements
  ([#1237](https://github.com/tefra/xsdata/pull/1237))

**Features**

- Share compiled jinja templates across generators
  ([#1235](https://github.com/tefra/xsdata/pull/1235))
- Add third-party license notices for bundled schemas and graphs util
  ([#1238](https://github.com/tefra/xsdata/pull/1238))

## 26.2 (2026-02-15)

**Fixes**

- Fix elements in same choice different branches incorrectly merged as list
  ([#1206](https://github.com/tefra/xsdata/pull/1206))

**Features**

- Infer XML required property from typing annotations
  ([#1208](https://github.com/tefra/xsdata/pull/1208))
- Generate required metadata only for attributes without default values
  ([#1208](https://github.com/tefra/xsdata/pull/1208))

## 26.1 (2026-01-20)

**Fixes**

- Fixed missing imports on inheriting multiple mixins for the same class
  ([#1156](https://github.com/tefra/xsdata/pull/1156))
- Fixed choice elements with minOccurs <= 1 not marked as optional
- Fixed incorrect max_occurs for elements in different choice blocks
  ([#1179](https://github.com/tefra/xsdata/pull/1179))
- Fixed AttributeError when retrieving subclasses from cython packages
  ([#1200](https://github.com/tefra/xsdata/pull/1200))

**Features**

- Added flag for specifying extensions
  ([#1168](https://github.com/tefra/xsdata/pull/1168))
- Added support for python 3.14 ([#1173](https://github.com/tefra/xsdata/pull/1173))
- Switched to Sequence when using generic containers
  ([#1201](https://github.com/tefra/xsdata/pull/1201))

**Deprecations**

- Removed Python 3.9 support ([#1189](https://github.com/tefra/xsdata/pull/1189))
  ([#1191](https://github.com/tefra/xsdata/pull/1191))
- Removed cli options union-type, kw-only, postponed-annotations are now always enabled
- Removed xsdata <SOURCE> shorthand ([#1128](https://github.com/tefra/xsdata/pull/1128))

## 25.7 (2025-07-06)

**Fixes**

- Ignore dynamic classes in auto-discovery mode.
  ([#1144](https://github.com/tefra/xsdata/pull/1144))
- Parsing tail content with nested mixed classes
  ([#1151](https://github.com/tefra/xsdata/pull/1151))

## 25.4 (2025-04-13)

**Features**

- Allow extensions to match module paths
  ([#1132](https://github.com/tefra/xsdata/pull/1132))

- Improve duplicate class names detection and resolution
  ([#1127](https://github.com/tefra/xsdata/pull/1127))

**Fixes**

- Resolve Code Quality Issue

## 24.12 (2024-12-22)

**Fixes**

- Set the default value of prohibited fields to None
  ([#1098](https://github.com/tefra/xsdata/pull/1098))

- Set body and fault as optional in output soap classes
  ([#1099](https://github.com/tefra/xsdata/pull/1099))

- Resolve a conflict with type location when an element and a complex type have the same
  name ([#1107](https://github.com/tefra/xsdata/pull/1107))

**Features**

- Allow Xml Parser subclasses to override how the root class is located
  ([#1090](https://github.com/tefra/xsdata/pull/1090))

- Include common soap encoding schema
  ([#1100](https://github.com/tefra/xsdata/pull/1100))

**Deprecations**

- Remove subscritable types config option
- Remove Type,Tuple,List,Dict from stop words
- Deprecate xsdata <SOURCE> shorthand, use xsdata generate <SOURCE> instead

## 24.11 (2024-11-03)

**Fixes**

- Avoid conflict with attributes named value when flattening extensions
  ([#1085](https://github.com/tefra/xsdata/pull/1085))

**Features**

- Add cli config to use generic collections
  ([#1082](https://github.com/tefra/xsdata/pull/1082))

**Deprecations**

- Drop support for python 3.8

## 24.9 (2024-09-21)

**Fixes**

- Fix typing annotations deprecation warning in Python 3.13
  ([#1077](https://github.com/tefra/xsdata/pull/1077))

**Features**

- Allow generators as array elements
  ([#1074](https://github.com/tefra/xsdata/pull/1074))

## 24.7 (2024-07-28)

**Features**

- Improve XML parsing performance on union elements with fixed attributes
  ([#1066](https://github.com/tefra/xsdata/pull/1066))
- Skip optional and nillable elements on XML Serializer
  ([#1066](https://github.com/tefra/xsdata/pull/1066))

**Fixes**

- Reset attr types derived from missing simple types
  ([#1062](https://github.com/tefra/xsdata/pull/1062))

## 24.6.1 (2024-06-28)

**Fixes**

- Ruff check command typo breaks generator with v0.5.0
  ([#1061](https://github.com/tefra/xsdata/pull/1061))

## 24.6 (2024-06-24)

**Features**

- Add class and field info in parsing warnings
  ([#1036](https://github.com/tefra/xsdata/pull/1036))
- Remove whitespace from bytes encoded xml strings
  ([#1037](https://github.com/tefra/xsdata/pull/1037))
- Improve codegen performance ([#1043](https://github.com/tefra/xsdata/pull/1043))

**Fixes**

- JSON serializer fails on derived elements
  ([#1053](https://github.com/tefra/xsdata/pull/1053))
- Update typing-extensions minimum version
  ([#1039](https://github.com/tefra/xsdata/pull/1039))
- Avoid using not-threadsafe warnings.catch_warning
  ([#1042](https://github.com/tefra/xsdata/pull/1042))
- Unnest classes doesn't update inner classes recursively
  ([#1047](https://github.com/tefra/xsdata/pull/1047))
- Restore support for optional lists
  ([#1053](https://github.com/tefra/xsdata/pull/1053))

## 24.5 (2024-05-07)

**Features**

- Rewrite TreeSerializer, drop support for native python ElementTree
  ([#1032](https://github.com/tefra/xsdata/pull/1032))
- Validate fields fixed values ([#1013](https://github.com/tefra/xsdata/pull/1013))
- Detect optional fields in dict mapper
- Refactor typing annotations analyze process
- Generate ForwardRef() instead of Type[]

**Fixes**

- Allow soap client config subclassing
  ([#1010](https://github.com/tefra/xsdata/pull/1010))
- Avoid recursive error on nested group references
  ([#1016](https://github.com/tefra/xsdata/pull/1016))
- Add warning for same module designation
  ([#1018](https://github.com/tefra/xsdata/pull/1018))

## 24.4 (2024-04-01)

**Features**

- Add xml and lxml tree serializers ([#975](https://github.com/tefra/xsdata/pull/975))
- Capture namespace prefixes in user dicts
  ([#978](https://github.com/tefra/xsdata/pull/978))
- Add cli option to generate wrapper fields
  ([#982](https://github.com/tefra/xsdata/pull/982))
- Support wrapper fields in JSON data bindings
  ([#982](https://github.com/tefra/xsdata/pull/982))
- Use abstract suffixes to resolve class name conflicts
  ([#985](https://github.com/tefra/xsdata/pull/985))
- Add the version number in the cli cache key
  ([#990](https://github.com/tefra/xsdata/pull/990))
- Use unicodedata.name for attrs with only special characters
  ([#993](https://github.com/tefra/xsdata/pull/993))
- Add src code excerpts on ruff errors
  ([#996](https://github.com/tefra/xsdata/pull/996))
- Detect circular imports and raise appropriate error
  ([#999](https://github.com/tefra/xsdata/pull/999))
- Add support for Python 3.13 ([#1001](https://github.com/tefra/xsdata/pull/1001))
- Add cli debug messages with performance stats

**Fixes**

- Use deepcopy to clone codegen models
  ([#980](https://github.com/tefra/xsdata/pull/980))
- Generate type hints for compound fields with token elements
  ([#997](https://github.com/tefra/xsdata/pull/997))
- Protect prohibited attrs from turning into lists
  ([#998](https://github.com/tefra/xsdata/pull/998))
- Convert child attr to list when parent is list
  ([#998](https://github.com/tefra/xsdata/pull/998))

## 24.3.1 (2024-03-10)

**Fixes**

- Unnest class with circular reference
  ([#974](https://github.com/tefra/xsdata/pull/974))

## 24.3 (2024-03-10)

**Features**

- Avoid flattening root elements ([#945](https://github.com/tefra/xsdata/pull/945))
- Avoid generating ambiguous choices ([#946](https://github.com/tefra/xsdata/pull/946))
- Added various type reference validations
  ([#966](https://github.com/tefra/xsdata/pull/966),
  [#967](https://github.com/tefra/xsdata/pull/967),
  [#968](https://github.com/tefra/xsdata/pull/968))
- Calculate circular references more accurately
  ([#969](https://github.com/tefra/xsdata/pull/969))
- Prettify codegen errors ([#970](https://github.com/tefra/xsdata/pull/970))
- Use Ruff to sort imports ([#972](https://github.com/tefra/xsdata/pull/972))

**Fixes**

- Move ruff format in the code generator
  ([#964](https://github.com/tefra/xsdata/pull/964))

## 24.2.1 (2024-02-19)

- Fixed FieldInfo type errors ([#949](https://github.com/tefra/xsdata/pull/949))
- Fixed private package names ([#950](https://github.com/tefra/xsdata/pull/950))

## 24.2 (2024-02-17)

- Added Dict encoder/decoder ([#921](https://github.com/tefra/xsdata/pull/921))
- Deprecated Serializer config pretty_print/pretty_print_indentation
  ([#942](https://github.com/tefra/xsdata/pull/942))
- Fixed lxml event writer to respect the encoding configuration
  ([#940](https://github.com/tefra/xsdata/pull/940))
- Migrated documentation to mkdocs with markdown
- Refactored project docstrings

## 24.1 (2024-01-04)

- Fixed XmlParser to ignore xsi attrs when fail on unknown attributes is enabled
  ([#846](https://github.com/tefra/xsdata/pull/846))
- Fixed parsing mandatory byte elements with no value
  ([#873](https://github.com/tefra/xsdata/pull/873))
- Fixed issue in json binding with union fields
  ([#864](https://github.com/tefra/xsdata/pull/864))
- Fixed PycodeSerializer to escape unicode characters in string values
  ([#877](https://github.com/tefra/xsdata/pull/877))
- Fixed compound field choices with forward references
  ([#886](https://github.com/tefra/xsdata/pull/886))
- Fixed google style docstrings to add missing colon
  ([#884](https://github.com/tefra/xsdata/pull/884))
- Fixed deprecation warnings for datetime.datetime.utcnow()
- Fixed XmlSerializer to ignore empty non-nillable/required tokens
  ([#902](https://github.com/tefra/xsdata/pull/902))
- Fixed issue with invalid variable names when using originalCase naming convention
  ([#881](https://github.com/tefra/xsdata/pull/881))
- Added type hints for compound fields
  ([#858](https://github.com/tefra/xsdata/pull/858),
  [#885](https://github.com/tefra/xsdata/pull/885))
- Added http header when loading remote resources
  ([#867](https://github.com/tefra/xsdata/pull/867))
- Added warning when converting parent field to a list
  ([#871](https://github.com/tefra/xsdata/pull/871))
- Added ruff to format generated code ([#892](https://github.com/tefra/xsdata/pull/892))
- Added option to use substitution group names for compound field name
  ([#905](https://github.com/tefra/xsdata/pull/905))
- Updated base64 decoding to enable validation
  ([#875](https://github.com/tefra/xsdata/pull/875))
- Updated generator to render prohibited parent fields with restriction extensions
  ([#908](https://github.com/tefra/xsdata/pull/908))
- Updated generator so plugins can easily override templates

## 23.8 (2023-08-12)

- Removed Python 3.7 support
- Fixed PycodeSerializer not adding imports for nested classes
- Fixed imports ordering
- Added support for strict content wildcard processing
  ([#803](https://github.com/tefra/xsdata/pull/803))

## 23.7 (2023-07-23)

- Fixed decimal converter to avoid scientific notations
  ([#826](https://github.com/tefra/xsdata/pull/826))
- Fixed nympy parameter docstring format
  ([#827](https://github.com/tefra/xsdata/pull/827))
- Fixed optional/required override validation
  ([#820](https://github.com/tefra/xsdata/pull/820))
- Fixed WSDL mapper to respect the elements original location
  ([#832](https://github.com/tefra/xsdata/pull/832))
- Added Python 3.12 support

## 23.6 (2023-06-24)

- Fixed conflicting enum values leading to wrong default values
  ([#806](https://github.com/tefra/xsdata/pull/806))
- Added support for custom decorators and base classes
  ([#793](https://github.com/tefra/xsdata/pull/793))
- Added parser config to load external dtd to resolve entities
  ([#797](https://github.com/tefra/xsdata/pull/797))
- Added requests sessions on the wsdl client transport
  ([#798](https://github.com/tefra/xsdata/pull/798))
- Added support subscriptable types and UnionType
  ([#801](https://github.com/tefra/xsdata/pull/801))
- Added option to restrict models package for auto-locator
  ([#809](https://github.com/tefra/xsdata/pull/809))
- Updated context to only cache supported classes
  ([#796](https://github.com/tefra/xsdata/pull/796))
- Removed tox requirement ([#800](https://github.com/tefra/xsdata/pull/800))
- Converted to pyproject.toml ([#802](https://github.com/tefra/xsdata/pull/802))

## 23.5 (2023-05-21)

- Fixed XML meta var index conflicts.
- Fixed mixed content handling for DTD elements.
  ([#749](https://github.com/tefra/xsdata/pull/749),
  [#762](https://github.com/tefra/xsdata/pull/762))
- Fixed an issue with required attributes turning into optional ones.
- Fixed calculation of min/max occurs when parsing XML/JSON documents.
  ([#756](https://github.com/tefra/xsdata/pull/756))
- Fixed calculation of min/max occurs when parsing DTD choice content types.
  ([#760](https://github.com/tefra/xsdata/pull/760))
- Fixed an issue when parsing tail content for compound wildcard elements.
- Fixed an issue with the code analyzer not fully processing some classes.
- Fixed an issue with the code analyzer taking forever to process very large
  enumerations. ([#776](https://github.com/tefra/xsdata/issue/776))
- Fixed an issue in the JSON parser with optional choice elements.
- Updated the transformer to silently ignore malformed JSON files.
  ([#750](https://github.com/tefra/xsdata/pull/750))
- Updated the override attribute handler to fix naming conflicts.
- Updated the override attribute handler to allow wildcard overrides.
- Updated conditions on extensions flattening (over-flattening).
  ([#754](https://github.com/tefra/xsdata/pull/754))
- Updated Group, AttributeGroup handling, skipping a few cases.
- Updated how min/max occurs are calculated with nested containers.
- Updated handling of element substitutions to treat them as choices.
  ([#786](https://github.com/tefra/xsdata/pull/786))
- Updated Pycodeserializer to skip default field values.
- Updated flattening restriction base classes when sequence elements are out of order.
- Updated docformatter to v1.6.5.
- Added support to override compound fields.
- Added support for multiple sequential groups in a class.
- Added support for non-list compound fields.
- Added support to mix list and non-list fields with sequence groups.
- Added an option to include headers in generated files.
  ([#746](https://github.com/tefra/xsdata/pull/746))
- Added an option to cache the initial load and mapping of resources.
- Added support for regular expressions in config substitutions.
  ([#755](https://github.com/tefra/xsdata/pull/755))
- Added a pretty print indentation option in the serializer config.
  ([#780](https://github.com/tefra/xsdata/pull/780))
- Added an option to set the encoding in the SOAP Client.
  ([#773](https://github.com/tefra/xsdata/pull/773))
- Added a CLI flag to show debug messages.
- Added a debug message for possible circular references during code generation.
- Added support to generate prohibited fields when they restrict parent fields.
  ([#781](https://github.com/tefra/xsdata/pull/781))

This release is bigger than intended and includes many major changes, that's why it took
so long.

## 22.12 (2022-12-17)

- Added option to ignore xml pattern restrictions
  [#727](https://github.com/tefra/xsdata/pull/727)
- Added globalns support via SerializerConfig
  [#724](https://github.com/tefra/xsdata/pull/724)
- Pinned docformatter version to v1.5.0 [#729](https://github.com/tefra/xsdata/pull/729)

## 22.11 (2022-11-06)

- Added list wrapper for elements and primitive nodes
  [#710](https://github.com/tefra/xsdata/pull/710)

## 22.9 (2022-09-24)

- Fixed code generation inconsistencies in different operating systems.
- Fixed circular imports error [#706](https://github.com/tefra/xsdata/pull/706)
- Fixed naming conflicts in imports [#706](https://github.com/tefra/xsdata/pull/706)
- Fixed issue with wrong occurrences in DTD code generation
  [#705](https://github.com/tefra/xsdata/pull/705)
- Fixed xs:group and xs:attrGroup name conflicts
  [#702](https://github.com/tefra/xsdata/pull/702)
- Added mathml3 in standard schemas

## 22.8 (2022-08-21)

- Added pycode serializer [#626](https://github.com/tefra/xsdata/issues/626)
- Added option to filter out unused global types
  [#691](https://github.com/tefra/xsdata/issues/691)
- Avoid using generics for mixed content when possible
  [#696](https://github.com/tefra/xsdata/pull/696)
- Removed support for python 3.6 [#671](https://github.com/tefra/xsdata/pull/671)

## 22.7 (2022-07-22)

- Fix empty lists do not get serialized
  [#686](https://github.com/tefra/xsdata/issues/686)
- Added external DTD code generator [#688](https://github.com/tefra/xsdata/pull/688)
- Added support for python 3.11

In the next release we will drop python 3.6 support!!!

## 22.5 (2022-05-08)

- Added support for xml date/time nanoseconds
  [#679](https://github.com/tefra/xsdata/pull/679)

## 22.4 (2022-04-10)

- Added config option to unnest classes
- Added new class meta option global_type, to hide classes from discovery
- Removed min/max length restrictions for enum type fields
- Allow builtin xml types to be fully extended
  [#672](https://github.com/tefra/xsdata/pull/672)

## 22.3 (2022-03-20)

- Added official support for python 3.11
- Fixed enumerations restricting complex types
  [#659](https://github.com/tefra/xsdata/issues/659)
- Fixed attribute name duplicate check to avoid invalid slugs

## 22.2 (2022-02-06)

- Fixed substitution groups on duplicate global types
  [#648](https://github.com/tefra/xsdata/issues/648)
- Added Postponed Annotations config option
  [#646](https://github.com/tefra/xsdata/issues/646)
- Added support for subclasses with different namespaces
  [#654](https://github.com/tefra/xsdata/issues/654)

## 22.1 (2022-01-23)

- Added recursive glob for cli dir source
  [#643](https://github.com/tefra/xsdata/issues/643)
- Added cfg options to change/force compound field names
  [#639](https://github.com/tefra/xsdata/issues/639)

## 21.12 (2021-12-05)

- Fixed wsdl generator to use operation name for rpc input messages
  [#609](https://github.com/tefra/xsdata/issues/609)
- Fixed wsdl generator to check for qualified elements for message part types
  [#612](https://github.com/tefra/xsdata/issues/612)
- Fixed compound field matcher to prefer exact types over derived
  [#617](https://github.com/tefra/xsdata/issues/617)
- Added async to the reserved keywords
  [#600](https://github.com/tefra/xsdata/issues/600)
- Added generator config for search & replace substitutions
  [#624](https://github.com/tefra/xsdata/issues/624)
- Updated code generator to remove abstract elements from class attrs
  [#627](https://github.com/tefra/xsdata/issues/627)
- Updated code generator to filter out all unused types
  [#629](https://github.com/tefra/xsdata/issues/629)

## 21.11 (2021-11-02)

- Fixed unescaped quotes in regex pattern
  [#592](https://github.com/tefra/xsdata/issues/592)
- Added config option fail_on_unknown_attributes
  [#597](https://github.com/tefra/xsdata/issues/597)
- Fixed build for python 3.10

## 21.9 (2021-09-04)

- Automate cli generate options [#578](https://github.com/tefra/xsdata/pull/578)
  - Generate cli options by the config model
  - Allow to enable/disable any flag
  - Allow to bypass any value from the config
  - Removed -cf/-ri as we can't have switches with short names

- Fixed generator not cascading default values to inner classes
  [#579](https://github.com/tefra/xsdata/issues/579)
- Re-raise xml syntax errors as xsdata.exceptions.ParserError
  [#571](https://github.com/tefra/xsdata/issues/571)
- Added cli summary with recovered warnings and issues
  [#583](https://github.com/tefra/xsdata/pull/583)
- Removed the native and lxml SAX handlers
  [#582](https://github.com/tefra/xsdata/issues/582)

## 21.8 (2021-08-03)

- Deprecated JsonSerializer indent property, use SerializerConfig instead
- Fixed SchemaMapper assigning wrong namespace for imported unqualified elements
- Fixed AttributeTypeHandler to maintain occurs between any flattening
- Fixed missing required field metadata property
- Fixed nillable fields not being marked as optional
- Fixed fields ordering during class reduce process (Codegen from xml/json)
- Added support for xs:defaultOpenContent:appliesToEmpty attribute
- Added ParserConfig class factory option
  [#549](https://github.com/tefra/xsdata/pull/549)
- Added SerializerConfig option to ignore optional default attributes
  [#555](https://github.com/tefra/xsdata/pull/555)
- Added warning on unexpected duplicate types
  [#564](https://github.com/tefra/xsdata/pull/564)
- Added GeneratorConfig support for kw_only and slots for python >= 3.10
- Added structure style namespace-clusters
  [#573](https://github.com/tefra/xsdata/pull/573)
- Updated text fields default value to empty string and marked as required
  [#570](https://github.com/tefra/xsdata/pull/570)
- Updated fields derived from xs:substitutionGroups to optional
- Updated fields derived from xs:any to optional
- Updated AttributeDefaultValueHandler to preserve acceptable default values
- Updated AttributeDefaultValueHandler to mark as optional any xsi:type attribute
- Updated xs:alternative handling to resemble xs:choice
- Updated mixed content handler to group all elements under wildcard
- Updated ElementMapper to detect nillable types
- Updated DictMapper to generate list of xs:anySimpleType for empty list nodes
- Updated the compatibility layer for dataclass style plugins
- Updated namespaces structure style to convert namespaces similar to jaxb
  - `http://www.w3.org/XML/1998/namespace` to `org.w3.XML.1998.namespace`

- Update binding process for nillable types and fields
  - nillable types can be initialized
  - nillable fields are initialized with None values

## 21.7 (2021-07-01)

- Fixed docstrings backslash escaping [#518](https://github.com/tefra/xsdata/pull/518)
- Fixed analyzer flattening bare types [#541](https://github.com/tefra/xsdata/pull/541)
- Fixed multiple issues with compound fields and override fields
  [#533](https://github.com/tefra/xsdata/pull/533)
- Fixed missing derived elements types during xml parsing
  [#541](https://github.com/tefra/xsdata/pull/541)
- Added structure style: clusters for smaller packages
  [#509](https://github.com/tefra/xsdata/pull/509)
- Added configuration to generate relative imports
  [#519](https://github.com/tefra/xsdata/pull/519)
- Added configuration to toggle all dataclasses features
  [#529](https://github.com/tefra/xsdata/pull/529)
- Added binding support for tuple typing annotations (frozen dataclasses)
  [#529](https://github.com/tefra/xsdata/pull/529)
- Added support to bind data directly from xml/lxml Element and ElementTree
  [#531](https://github.com/tefra/xsdata/pull/531)
  [#546](https://github.com/tefra/xsdata/pull/546)
- Updated analyzer to avoid same name for outer-inner classes
  [#511](https://github.com/tefra/xsdata/pull/511)
- Updated cli to fail early if config file is invalid
  [#514](https://github.com/tefra/xsdata/pull/514)
- Updated cli to remove setuptools from runtime dependencies
  [#515](https://github.com/tefra/xsdata/pull/515)
- Updated analyzer to relax override field validations completely
  [#516](https://github.com/tefra/xsdata/pull/516)
- Updated analyzer to sort classes before class name conflict resolution
  [#517](https://github.com/tefra/xsdata/pull/517)
- Updated JSON parser to attempt binding against subclasses
  [#527](https://github.com/tefra/xsdata/pull/527)
- Updated analyzer to guard against multiple substitution group runs
  [#538](https://github.com/tefra/xsdata/pull/538)
- Updated code generation to use case-sensitive reserved words
  [#545](https://github.com/tefra/xsdata/pull/545)

## 21.6 (2021-06-01)

- Fixed no args Dict annotation, raising an exception
  [#494](https://github.com/tefra/xsdata/issues/494)
- Fixed original name case not working for field names
  [#498](https://github.com/tefra/xsdata/issues/498)
- Fixed element type resolution with duplicate name conflicts
  [#503](https://github.com/tefra/xsdata/issues/503)
- Added handler to flatten bare inner classes
- Added the ability for custom types to subclass named tuples
- Added keyword meta in the reserved words
  [#491](https://github.com/tefra/xsdata/issues/491)
- Added new xml type `Ignore` to skip fields during binding
  [#504](https://github.com/tefra/xsdata/issues/504)
- Updated generic model DerivedElement.substituted flag with xsi:type
- Updated core components to improve binding performance
  - Converted almost all internal dataclasses to simple objects with **slots**
  - Converted the internal xml date/time types to named tuples
  - Reduced models metadata lookup times and memory footprint

- Updated JSON parser [#495](https://github.com/tefra/xsdata/issues/495)
  - Support failing on unknown properties
  - Support required properties
  - Support parser config
  - Stricter binding process
  - Enhance DerivedElement support

- Moved Definitive XML Schema tests to the samples repository

## 21.5 (2021-05-07)

- Added output structure style single-package
  [#469](https://github.com/tefra/xsdata/issues/469)
- Added support for marshalling array of objects for json
  [#448](https://github.com/tefra/xsdata/issues/448)
- Added support to generate code from raw json documents
  [#445](https://github.com/tefra/xsdata/issues/445)
- Added docstring style Blank to avoid generating them
  [#460](https://github.com/tefra/xsdata/issues/460)
- Added validations for non-supported type hints
- Added support for python 3.10
- Generate package **all** lists [#459](https://github.com/tefra/xsdata/issues/459)
- Generate factory for xs:list enumeration default values
  [#471](https://github.com/tefra/xsdata/issues/471)
- Avoid generating prohibited elements with maxOccurs==0
  [#478](https://github.com/tefra/xsdata/issues/478)
- Avoid generating identical overriding fields
  [#466](https://github.com/tefra/xsdata/issues/466)
- Fixed flattening base classes if they are also subclasses
  [#473](https://github.com/tefra/xsdata/issues/473)
- Fixed unchecked class name conflict resolution
  [#457](https://github.com/tefra/xsdata/issues/457)
- Refactored context components to improve binding performance
  [#476](https://github.com/tefra/xsdata/issues/476)

## 21.4 (2021-04-02)

- Split requirements to extras cli, soap and lxml
  [#419](https://github.com/tefra/xsdata/issues/419)
- Fixed parser conflict when an attribute and element field have the same qualified name
- Added cli auto-detection for source types, removed cli flag `--wsdl`
- Added cli support to generate code from raw xml documents
- Added cli entry point to allow pluggable output formats
  [#429](https://github.com/tefra/xsdata/issues/429)
- Added cli short flags for all options and flags
- Added handler to set effective choice groups
  [#433](https://github.com/tefra/xsdata/issues/433)
- Moved plantUML output format to a standalone
  [plugin](https://github.com/tefra/xsdata-plantuml)
- Updated xml parser to allow unions of primitive and class types
- Updated XmlDateTime parser to catch invalid cases with extra leading zeros
- Updated QName converter to validate uri/ncname when parsing string representations
- Updated JsonParser to allow parsing from filename string
- Updated cli option `--compound-fields` to a boolean flag

## 21.3 (2021-03-04)

- Added constant name convention config
  [#407](https://github.com/tefra/xsdata/issues/407)
- Added naming schemes screaming snake case and original case
- Updated xsi:lookup on xs:any derived elements
  [#315](https://github.com/tefra/xsdata/issues/315)
- Updated fields restriction inheritance
  [#417](https://github.com/tefra/xsdata/issues/417)
- Updated cli to allow package override from arguments
  [#416](https://github.com/tefra/xsdata/issues/416)
- Updated code generation to merge duplicate global types earlier
  [#406](https://github.com/tefra/xsdata/issues/406)
- Fixed docstrings issue breaking python syntax
  [#403](https://github.com/tefra/xsdata/issues/403)
- Fixed bindings for nillable content without workarounds
  [#408](https://github.com/tefra/xsdata/issues/408)
- Fixed resolver to apply aliases on extensions and choice fields
  [#414](https://github.com/tefra/xsdata/issues/414)
- Fixed schema models limiting xs:appinfo occurrences
  [#420](https://github.com/tefra/xsdata/issues/420)
- Decoupled core systems from click and lxml

**Notice**: In the next release installation profiles will be introduced that will turn
the cli, lxml and soap features **optional**.

## 21.2 (2021-02-02)

- Added class name context for user naming schemes
  [#348](https://github.com/tefra/xsdata/issues/348)
- Added mixed pascal naming scheme [#348](https://github.com/tefra/xsdata/issues/348)
- Added access to element/attribute name generators
  [#381](https://github.com/tefra/xsdata/issues/381)
- Added XmlHexBinary/XmlBase64Binary builtin data types
  [#387](https://github.com/tefra/xsdata/issues/387)
- Added support for xs:anyType root elements
  [#399](https://github.com/tefra/xsdata/issues/399)
- Updated JSON binding modules to use the fields local name
  [#389](https://github.com/tefra/xsdata/issues/389)
- Updated enum classes generation
  - Promote all inner enums to root [#383](https://github.com/tefra/xsdata/issues/383)
  - Fixed issues with producing invalid members
    [#385](https://github.com/tefra/xsdata/issues/385)
  - Added support for list/tuple member values
- Updated parsers accuracy for Union types
- Updated dependency resolution accuracy
- Update base classes generation strategies
- Updated builtin data types with helper constructors/methods
- Fixed inner class names conflicts [#375](https://github.com/tefra/xsdata/issues/375)
- Fixed issue not generating fields derived from xs:alternative elements
  [#393](https://github.com/tefra/xsdata/issues/393)
- Fixed duplicate root class name regression from v20.12
- Fixed issue adding unused lib imports
- Fixed issue adding unused name properties to choice elements

This is a sleeper release ✨✨✨ so many code generation improvements and finally the
JSON binding is aligned with XML.

## 21.1 (2021-01-08)

- Fixed XmlWriter converting attribute keys to QName.
  [#346](https://github.com/tefra/xsdata/issues/346)
- Set empty complexType base to anySimpleType
  [#349](https://github.com/tefra/xsdata/issues/349)
- Improve duplicate attr names detection
  [#351](https://github.com/tefra/xsdata/issues/351)
- Add SerializerConfig::xml_declaration option
  [#357](https://github.com/tefra/xsdata/issues/357)
- Generate default value/factory for compound fields
  [#359](https://github.com/tefra/xsdata/issues/359)
- Fixed default value for token fields
  [#360](https://github.com/tefra/xsdata/issues/360)
- Add doc metadata for compound fields
  [#362](https://github.com/tefra/xsdata/issues/362)
- JsonParser: handle class and primitive unions
  [#369](https://github.com/tefra/xsdata/issues/369)
- Update python mappings [#366](https://github.com/tefra/xsdata/issues/366)
  - Map xs:hexBinary and xs:base64Binary to bytes
  - Map xs:date/time types to builtin types XmlDate/Time
  - Map xs:duration to builtin type XmlDuration
  - Map xs:g[Year[Month[Day]]] to builtin type XmlPeriod
  - Map xs:Notation to QName
  - Add converter adapters for datetime.date/time
  - Add fields metadata key 'format' for time/date/binary types
  - Fixed issues with default literal values
  - Fixed issue with random field types order

## 20.12 (2020-12-10)

- Added SerializerConfig with new options.
  [#268](https://github.com/tefra/xsdata/issues/268),
  [#320](https://github.com/tefra/xsdata/issues/320)
- Added docstring styles: rst, google, numpy, accessible.
  [#318](https://github.com/tefra/xsdata/issues/318),
  [#340](https://github.com/tefra/xsdata/issues/340)
- Added `max line length` generator configuration.
  [#342](https://github.com/tefra/xsdata/issues/342)
- Added dynamic type locator for parsers.
  [#332](https://github.com/tefra/xsdata/issues/332)
- Fixed multiple issues with json binding.
  `98[7%](https://github.com/tefra/xsdata-w3c-tests/actions) successful roundtrips

## 20.11.1 (2020-11-13)

- Catch all type errors on xsi cache build
  [#316](https://github.com/tefra/xsdata/issues/316)

## 20.11 (2020-11-10)

- Added sub command to download remote schemas and definitions.
  [#279](https://github.com/tefra/xsdata/issues/279)
- Added new optional xml type `Elements` to maintain ordering for repeatable choices.
  [#296](https://github.com/tefra/xsdata/issues/296)
- Added xsi:type lookup procedure for xs:anyType derived elements.
  [#306](https://github.com/tefra/xsdata/issues/306)
- Updated simple type flattening detection.
  [#286](https://github.com/tefra/xsdata/issues/286)
- Updated generator to allow namespace structure on schemas without target namespace.
- Updated generator to avoid writing min/max occurs metadata for implied values.
  [#297](https://github.com/tefra/xsdata/issues/297)
- Update generator to use literal dictionary initialization.
- Updated parser security, disable lxml network and entities resolve.
- Fixed field types detection for elements with xs:alternative children.
  [#284](https://github.com/tefra/xsdata/issues/284)
- Fixed file generation to enforce default charset UTF-8.
  [#302](https://github.com/tefra/xsdata/issues/302)
- Fixed jinja2 undefined namespace var collision.
  [#298](https://github.com/tefra/xsdata/issues/298)
- Fixed import class name collision. [#300](https://github.com/tefra/xsdata/issues/300)
- Fixed restriction inheritance on xs:group elements.
  [#301](https://github.com/tefra/xsdata/issues/301)

## 20.10 (2020-10-02)

- Fixed generator adding multiple default value fields.
  [#249](https://github.com/tefra/xsdata/issues/249)
- Fixed generator not applying nested container restrictions.
  [#263](https://github.com/tefra/xsdata/issues/253)
- Fixed generator to avoid case insensitive class name conflicts.
  [#269](https://github.com/tefra/xsdata/issues/269)
- Fixed generator rendering unused simple types.
- Fixed generator unsorted libraries imports.
- Fixed JsonParser trying to parse init=False fields.
  [#253](https://github.com/tefra/xsdata/issues/253)
- Fixed NodeParser binding tail content more than once with mixed vars.
  [#256](https://github.com/tefra/xsdata/issues/256)
- Added XmlWriter interface to decouple serialize from lxml.
  [#247](https://github.com/tefra/xsdata/issues/247)
- Added native python xml content writer XmlEventWriter. ✨✨✨
- Added lxml based content writer LxmlEventWriter.
- Added generator config with options to control naming cases and aliases.
  [#265](https://github.com/tefra/xsdata/issues/265)
- Updated field xml type auto-detection to be more flexible.
  [#246](https://github.com/tefra/xsdata/issues/246)
- Updated EnumConverter to resort to canonical form matching as last resort.
  [#273](https://github.com/tefra/xsdata/issues/273)
- Updated support for derived elements.
  [#267](https://github.com/tefra/xsdata/issues/267)

This is my favorite release so far, maybe because xsdata reached one year of development
✨✨✨ or maybe because some of the last original components finally got the rewrite
they deserved.

## 20.9 (2020-09-03)

- Added field metadata key `tokens` for xs:list or xs:NMTOKENS derived elements.
- Added datatype factory to register custom converters.
- Added XmlHandler interface to decouple parsing from lxml.
- Added lxml based content handlers: LxmlEventHandler, LxmlSaxHandler
- Added native python xml content handlers: XmlEventHandler, XmlSaxHandler
- Added support for python >= 3.6 [#241](https://github.com/tefra/xsdata/issues/241)
- Added codegen for soap 1.1 fault messages.
- Fixed converting to enum members derived from xs:NMTOKENS.
- Fixed package level import naming conflicts.
  [#228](https://github.com/tefra/xsdata/issues/206)
- Fixed xml serializing to allow empty strings in attribute values.
  [#230](https://github.com/tefra/xsdata/issues/230)
- Fixed xml serializing for mixed content with non generics.
  [#238](https://github.com/tefra/xsdata/issues/238)

## 20.8 (2020-08-01)

- Added codegen support for **WSDL 1.1 and SOAP 1.1** bindings.
- Added experimental web services client.
- Added cli flag `--ns-struct` to group classes by target namespaces.
  [#206](https://github.com/tefra/xsdata/issues/206)
- Added parser config to support xinclude statements.
  [#207](https://github.com/tefra/xsdata/issues/207)
- Added new xml union node to improve bindings for fields with union type.
  [#207](https://github.com/tefra/xsdata/issues/207)
- Fixed class resolve issue with mixed namespaces.
  [#204](https://github.com/tefra/xsdata/issues/204)
- Fixed attribute comparison issue. [#209](https://github.com/tefra/xsdata/issues/209)
- Fixed data type mapping for various schema elements.
  [#221](https://github.com/tefra/xsdata/issues/221)
- Fixed mixed content handling. [#213](https://github.com/tefra/xsdata/issues/213)
- Code cleanup & 100% coverage.

## 20.7 (2020-07-04)

- Updated analyzer to allow abstract types to be generated.
  [#199](https://github.com/tefra/xsdata/issues/199)
- Removed support to generate code from multiple sources.
  [#172](https://github.com/tefra/xsdata/issues/172)
- Fixed naming conflict with AttributeGroup analyzer handler.
  [#194](https://github.com/tefra/xsdata/issues/194)
- Fixed analyzer to merge redefined attribute groups.
  [#196](https://github.com/tefra/xsdata/issues/196)
- Fixed analyzer to block inheritance on xs:override derived types.
  [#198](https://github.com/tefra/xsdata/issues/198)
- Refactored code to prepare for wsdl support.

## 20.6 (2020-06-01)

- Updated XmlSerializer to render default namespace whenever possible.
- Fixed issue generating modules outside the target package.
- Fixed issue not creating nested package **init** files.
- Code cleanup & docstrings

## 20.5.5 (2020-05-23)

- Added version option in the xsdata cli.
- Added generation of missing python **init** files.
- Added support for default values to inner enum classes.
- Fixed multiple issues with abstract classes and attributes/extension flattening.
- Fixed instance cross references causing codegen unpredictable results.
- Fixed xml serialization of wildcard attributes with user defined model values.
- Fixed issue with redefined/override elements with annotations.
- Fixed expand attribute groups recursively.
- Fixed false positive circular references.
- Fixed enumeration unions detection.
- Refactored ClassAnalyzer to smaller components.

## 20.5.4 (2020-05-15)

- Fix flattening enumeration unions.
- Fix generation for enum fields with default/fixed value.
- Fix duplicate attribute names handler to be case-insensitive.

## 20.5.1 (2020-05-14)

- Added support to fetch remote schemas.
- Updated duplicate attribute names handling.
- Updated code generation for enum type fields and default values.
- Fixed issue not generating classes derived from simple types.
- Fixed analyzer reaching the maximum recursion depth.
- Fixed analyzer to flatten properly inner self referencing classes.
- Moved dataclasses python conventions to jinja filters.

## 20.5 (2020-05-02)

- Updated codegen cli to accept multiple definitions or directories as argument.
- Update ClassBuilder to recursively search for anonymous types.
- Updated XmlParser to be thread-safe.
- Added performance tweaks on XmlParser.
- Added parser config to fail or not on unknown properties.
- Fixed primitive types being marked as forward references.
- Fixed nested restrictions on xs:simpleType.
- Fixed ClassAnalyzer to recover/ignore missing types.

## 20.4.2 (2020-04-21)

- Added support for abstract xsi:types in XmlParser.
- Added cache for event names in XmlParser.
- Added sanitization for generated module names.
- Fixed not flattening abstract extension.
- Fixed extension name conflicts between simple and complex types.
- Fixed possible memory leak in CodeWriter.
- Fixed looping variables twice to find next node in XmlParser.
- Fixed CodeWriter adding unnecessary new lines.

## 20.4.1 (2020-04-13)

- Fixed open content attribute with mode suffix to be generated last.
- Fixed issues with wildcard and mixed content parsing.
- Updated xs:qname mapping to lxml.QName
- Updated support for xs:list.
- Updated parser to ignore xsi:type attributes default/fixed values.
- Refactored code components.
- Pass more than 99% of the `W3C XML Schema 1.1 test cases
  https://travis-ci.org/tefra/xsdata-w3c-tests

## 20.4 (2020-04-01)

- Added support for sequential fields.
- Added support for open content.
- Added support multiple redefined elements.
- Updated support for wildcards to be aware of generic namespaces.
- Updated support for wildcards to be aware of non-generic objects.
- Updated codegen to run after fully parsing all the definitions.
- Updated codegen to skip unresolved schema locations.
- Updated xml parser to ignore comments.
- Updated xml parser to retain a copy of the input namespaces.
- Fixed issues with nillable fields being ignored.
- Fixed multiple issues with wrong restrictions being applied.
- Fixed binding issues when there are naming conflicts.
- Fixed serialization for inf/nan/exponential float and decimal values.
- Fixed naming conflicts with class/package names.
- Fixed multiple circular import issues during parsing and code generation.
- Pass more than 98% of the `W3C XML Schema 1.1 test cases
  https://travis-ci.org/tefra/xsdata-w3c-tests

## 20.3 (2020-03-01)

- Added copies of common schemas xlink, xsi, xml.
- Added XML Schema 1.1 models and properties.
- Added support for redefines, overrides, alternatives and default attributes.
- Added missing xsd data types: dateTimestamp, anyType, anyAtomicType.
- Added protection against duplicate class fields enumerations.
- Added python common types to the stop word list.
- Updated wildcards parsing to avoid duplicate elements.
- Updated native datatype detection made stricter.
- Updated enumerations generation to sort and filter values.
- Updated mapping xs:decimal to python Decimal
- Fixed elements/attribute not inheriting namespaces from references.
- Fixed module names collisions.
- Fixed self referencing classes.
- Fixed class name collisions complexTypes vs elements.
- Fixed parsers not respecting default values.
- Fixed AbstractXmlParser to handle leafless root nodes.
- Pass more than 90% of the `W3C XML Schema 1.1 test cases
  https://travis-ci.org/tefra/xsdata-w3c-tests.

## 20.2 (2020-02-09)

- Added support xs:any and xs:anyAttribute elements.
- Added support for auto-detecting XML Schema namespace prefix.
- Added support for xml datatypes lang and base.
- Refactored SchemaParser to use the XmlParser.
- Updated XmlParser to bind after elements are fully parsed.

## 20.1.3 (2020-01-26)

- Fixed elements min|man occurs inheritance from their container.
- Fixed global elements and attributes are now always qualified.
- Fixed including no namespace schemas.
- Fixed list elements attribute handling.
- Added support for unqualified elements.
- Added support for qualified attributes.
- Added support for nillable elements.
- Added support for unions of member and simple types.
- Added binding test suite

## 20.1.2 (2020-01-13)

- Generate anonymous Enumerations
- Generate attributes from List and Union elements
- Fix restriction inheritance
- Officially support python 3.8
- Completely migrate to setup.cfg
- Introduce integration test suite

## 20.1.1 (2020-01-09)

- Change print mode to print rendered output
- Added new format PlantUML class diagram to replace the old print/debug mode

## 20.1 (2020-01-07)

- Initial release
