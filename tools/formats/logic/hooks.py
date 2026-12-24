"""What the generic tools ask the codec of the map logic (toolkit/snesdis/codec/registry.py). Everything from 8F:8000 to 90:C000 is one file whose words
count from its own start or from the start of a block (the `unit` line in db/modules/logic/trace.txt). The only fields that the database has as pointers
are the places of the blocks at its start (db/seeds.txt), $FFFFFF for a map without one; a --mod build wants to hear of each of them."""
FILE, SIZE, MAPS, FORM = 0x8F8000, 3, 242, "ptr24 base=8F org=$8000"
whole = True


def pointer_fields(_rom):
    return []


def edited_fields(address, data, _tree):
    if address != FILE:
        return []
    return [(at, (FILE + (data[at + 2] << 16), data[at] | data[at + 1] << 8), FORM) for at in range(0, SIZE * MAPS, SIZE) if data[at + 2] != 0xFF]
