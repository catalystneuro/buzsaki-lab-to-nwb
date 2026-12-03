"""External resource (HERD) annotations for the Valero conversion (DANDI:000568).

The terms are stored in the NWB file's ``external_resources`` group, read back with
``nwbfile.external_resources.to_dataframe()``. Each term was checked on the EBI Ontology Lookup Service, and the
brain region on the Allen Brain Atlas API (api.brain-map.org/api/v2/data/Structure/382.json).
"""

from pynwb import NWBFile

from buzsaki_lab_to_nwb.utils.identifiers import add_identifier_refs


def obo(curie: str) -> tuple:
    """The CURIE and its OBO PURL."""
    return curie, "http://purl.obolibrary.org/obo/" + curie.replace(":", "_")


SPECIES = {"Mus musculus": obo("NCBITaxon:10090")}
SEX = {"M": obo("PATO:0000384"), "F": obo("PATO:0000383")}  # male, female
# Allen Mouse Brain Atlas (CCF) structure 382, "Field CA1": the atlas is mouse-specific, where UBERON is cross-species.
LOCATIONS = {"CA1": obo("MBA:382")}
# `cell_type` of the units table (CellExplorer putativeCellType)
CELL_TYPES = {
    "Pyramidal Cell": obo("CL:0000598"),  # pyramidal neuron
    "Narrow Interneuron": obo("CL:0000099"),  # interneuron
    "Wide Interneuron": obo("CL:0000099"),
}


def _add_column_terms(herd, column, terms: dict):
    for value in sorted(set(column.data[:])):
        if value in terms:
            entity_id, entity_uri = terms[value]
            herd.add_ref(container=column, key=value, entity_id=entity_id, entity_uri=entity_uri)


def add_external_resources(nwbfile: NWBFile):
    """Annotate the species, sex, electrode locations and cell types of an NWB file before it is written."""
    herd = nwbfile.get_external_resources()
    add_identifier_refs(nwbfile)
    subject = nwbfile.subject
    if subject is not None:
        for attribute, terms in (("species", SPECIES), ("sex", SEX)):
            value = getattr(subject, attribute)
            if value in terms:
                entity_id, entity_uri = terms[value]
                herd.add_ref(container=subject, attribute=attribute, entity_id=entity_id, entity_uri=entity_uri)
    for group in nwbfile.electrode_groups.values():
        if group.location in LOCATIONS:
            entity_id, entity_uri = LOCATIONS[group.location]
            herd.add_ref(container=group, attribute="location", entity_id=entity_id, entity_uri=entity_uri)
    if nwbfile.electrodes is not None:
        _add_column_terms(herd, nwbfile.electrodes["location"], LOCATIONS)
    if nwbfile.units is not None and "cell_type" in nwbfile.units.colnames:
        _add_column_terms(herd, nwbfile.units["cell_type"], CELL_TYPES)
