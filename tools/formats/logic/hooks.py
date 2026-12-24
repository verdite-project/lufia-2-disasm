"""What the generic tools ask the codec of the map logic (toolkit/snesdis/codec/registry.py): there is no address to report. Everything from 8F:8000 to
90:C000 is one file whose words count from its own start or from the start of a block (the `unit` line in db/modules/logic/trace.txt)."""
whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []
