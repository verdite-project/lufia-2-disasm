"""What the generic tools ask the codec of the scripts (toolkit/snesdis/codec/registry.py).

There is no address to report: everything from 87:8000 to 8E:B000 is one file whose words count from its own start or from the start of a map
(the `unit` lines in db/modules/script/trace.txt keep it in one piece), and the words of the dictionary count from the dictionary.
"""
whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []
