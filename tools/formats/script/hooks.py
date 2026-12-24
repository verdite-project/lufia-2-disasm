"""What the generic tools ask the codec of the scripts (toolkit/snesdis/codec/registry.py).

Everything from 87:8000 to 8E:B000 is one file whose words count from its own start or from the start of a map (the `unit` lines in
db/modules/script/trace.txt keep it in one piece), and the words of the dictionary count from the dictionary. The only fields that the database has as
pointers are the places of the scripts in the 242 records of the maps (db/seeds.txt); a --mod build wants to hear of each of them.
"""
FILE, RECORDS, SIZE, MAPS, FORM = 0x878000, 0x10, 8, 242, "ptr24 base=87 org=$8000"
whole = True


def pointer_fields(_rom):
    return []


def edited_fields(address, data, _tree):
    if address != FILE:
        return []
    return [(at, (FILE + (data[at + 2] << 16), data[at] | data[at + 1] << 8), FORM) for at in range(RECORDS, RECORDS + SIZE * MAPS, SIZE)]
