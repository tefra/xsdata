# Architecture

The [ResourceTransformer][xsdata.codegen.transformer.ResourceTransformer] is the
orchestrator of the code generation procedure.

```mermaid
graph LR
    A[Load Resources] --> B(Parse transfer objects)
    B --> C[Convert to classes]
    C --> D[Analyze classes]
    D--> E[Write Output]
```

## Load Resource

The code generator accepts URIs indicating either local or remote file locations.

The resource type (xsd, wsdl, dtd, xml, json) is identified based on the file extension.
If it's missing or unknown, like `.bpmn`, the loader looks at the root element, or at
the syntax for dtd and json.

If a resource cannot be accessed, a warning is issued, and the program continues its
normal flow. In the case of circular imports, resources are loaded only once.

## Parse transfer objects

A resource-specific parser is utilized to bind document information to transfer objects.
Additionally, the parsers are responsible for assigning common values required for later
analysis, such as locations, a namespace prefix-URI map, and common namespaces like xsi
and xlink.

- XSD: [SchemaParser][xsdata.codegen.parsers.SchemaParser]
- DTD: [DtdParser][xsdata.codegen.parsers.DtdParser]
- WSDL: [DefinitionsParser][xsdata.codegen.parsers.DefinitionsParser]
- XML: [TreeParser][xsdata.formats.dataclass.parsers.TreeParser]
- JSON: [json.loads][]

## Convert to classes

A resource-specific parser is utilized to convert the transfer objects to codegen
classes. These mappers encapsulate the pertinent logic detailing how the resource types
should be interpreted.

- XSD: [SchemaMapper][xsdata.codegen.mappers.SchemaMapper]
- DTD: [DtdMapper][xsdata.codegen.mappers.DtdMapper]
- WSDL: [DefinitionsMapper][xsdata.codegen.mappers.DefinitionsMapper]
- XML: [ElementMapper][xsdata.codegen.mappers.ElementMapper]
- JSON: [DictMapper][xsdata.codegen.mappers.DictMapper]

## Analyze classes

```mermaid
graph LR
    A[Validate classes] --> B(Process classes)
    B --> C[Validate class references]
```

### Validate Classes

- Remove types with unknown references

```xml
<xs:element name="root" ref="xs:missingOrUnknown"/>
```

- Remove duplicate types: Keep the outermost one from `xs:override` or `xs:redefine`,
  otherwise the last definition

```xml
<xs:element name="root" ref="RootType"/>
<xs:element name="root" ref="RootType"/>
```

- Remove duplicate overridden types:

```xml
<xs:override schemaLocation="over005a.xsd">
    <xs:attribute name="code" type="xs:date"/>
</xs:override>
```

- Merge redefined types:

```xml
<xs:redefine schemaLocation="schZ006.xsd">
    <xs:group name="GCustomDimProps">
        <xs:sequence>
            <xs:element name="DisplayInfo"	type="xs:unsignedInt"/>
        </xs:sequence>
    </xs:group>
</xs:redefine>
```

API: [xsdata.codegen.validator.ClassValidator][]

Then [MatchFilters][xsdata.codegen.handlers.MatchFilters] finds the classes the
[filters](config.md#filter-settings) of the config refer to, while they still have the
names of the schema.

### Analyze Classes

The classes are wrapped in a [ClassContainer][xsdata.codegen.container.ClassContainer]
instance. It finds classes by name and runs the handlers.

The process has several steps, each with its own handlers. All classes pass through a
step before the next one starts, because the steps depend on their order.

### Step: Ungroup

- [MergeUnionEnumerations][xsdata.codegen.handlers.MergeUnionEnumerations]
- [FlattenAttributeGroups][xsdata.codegen.handlers.FlattenAttributeGroups]
- [FlattenAlternatives][xsdata.codegen.handlers.FlattenAlternatives]

### Step: Flatten

- [CalculateAttributePaths][xsdata.codegen.handlers.CalculateAttributePaths]
- [FlattenClassExtensions][xsdata.codegen.handlers.FlattenClassExtensions]
- [SanitizeEnumerationClass][xsdata.codegen.handlers.SanitizeEnumerationClass]
- [UpdateAttributesEffectiveChoice][xsdata.codegen.handlers.UpdateAttributesEffectiveChoice]
- [UnnestInnerClasses][xsdata.codegen.handlers.UnnestInnerClasses]
- [AddAttributeSubstitutions][xsdata.codegen.handlers.AddAttributeSubstitutions]
- [ProcessAttributeTypes][xsdata.codegen.handlers.ProcessAttributeTypes]
- [MergeAttributes][xsdata.codegen.handlers.MergeAttributes]
- [CalculateAttributeOccurrences][xsdata.codegen.handlers.CalculateAttributeOccurrences]
- [ProcessMixedContentClass][xsdata.codegen.handlers.ProcessMixedContentClass]

### Step: Filter

- [FilterClasses][xsdata.codegen.handlers.FilterClasses]

### Step: Sanitize

- [ResetAttributeSequences][xsdata.codegen.handlers.ResetAttributeSequences]
- [RenameDuplicateAttributes][xsdata.codegen.handlers.RenameDuplicateAttributes]

### Step: Resolve

- [AddNillableContentOverrides][xsdata.codegen.handlers.AddNillableContentOverrides]
- [ValidateAttributesOverrides][xsdata.codegen.handlers.ValidateAttributesOverrides]

### Step: Cleanup

- [VacuumInnerClasses][xsdata.codegen.handlers.VacuumInnerClasses]

### Step: Finalize

- [DetectCircularReferences][xsdata.codegen.handlers.DetectCircularReferences]
- [CreateCompoundFields][xsdata.codegen.handlers.CreateCompoundFields]
- [CreateWrapperFields][xsdata.codegen.handlers.CreateWrapperFields]
- [DisambiguateChoices][xsdata.codegen.handlers.DisambiguateChoices]
- [SanitizeAttributesDefaultValue][xsdata.codegen.handlers.SanitizeAttributesDefaultValue]
- [ResetAttributeSequenceNumbers][xsdata.codegen.handlers.ResetAttributeSequenceNumbers]

### Step: Designate

- [MergeDuplicateClasses][xsdata.codegen.handlers.MergeDuplicateClasses]
- [RenameDuplicateClasses][xsdata.codegen.handlers.RenameDuplicateClasses]
- [ValidateReferences][xsdata.codegen.handlers.ValidateReferences]
- [DesignateClassPackages][xsdata.codegen.handlers.DesignateClassPackages]
