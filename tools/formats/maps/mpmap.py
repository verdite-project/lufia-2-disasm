"""A map as a TMX file, the text form of the map editor Tiled (docs/map.md): each layer is a list of numbers, row by row.

    back, main      metatile + 1 (0 is taken for metatile 0). main is the layer the party walks on
    far             the one layer of the files further_1 and further_2
    walls           1101 closed at the top, 1102 closed at the left, 1103 both
    rooms           1201 to 1203 the two bits for the rooms
    heights         1301 to 1303 the two bits for the height
The last three belong to main; one that has only 0 is not written. The properties of the map are the values of the five registers, the property of
a layer is the word that says how it moves.
"""
import xml.etree.ElementTree as ET

import mpblocks as B
from mpblocks import MapError
from mptext import At, number, write

MARKS = (("walls", 1101, B.WALLS), ("rooms", 1201, B.ROOMS), ("heights", 1301, B.HEIGHTS))
MAIN = 1
FURTHER = ("far",)
NAMES = ("back", "main", "layer 2", "layer 3")
SHEET = 32                              # metatiles in a row of the sheet


def layer_names(name):
    return FURTHER if name.startswith("further") else NAMES


def _csv(values, width):
    rows = [",".join(map(str, values[i:i + width])) for i in range(0, len(values), width)]
    return ",\n".join(rows)


def show(m, name):
    width, height = m.layers[0].width, m.layers[0].height
    names = layer_names(name)
    if len(m.layers) > len(names) or any((x.width, x.height) != (width, height) for x in m.layers):
        raise MapError("layers that this form can not hold")
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="16" tileheight="16" infinite="0">' % (width, height),
           " <properties>"]
    out += ['  <property name="%s" value="$%02X"/>' % (n, v) for n, v in zip(B.REGISTERS, m.registers)]
    out += [" </properties>",
            ' <tileset firstgid="1" name="metatiles" tilewidth="16" tileheight="16" tilecount="1024" columns="%d">' % SHEET,
            '  <image source="../look/%s.png" width="%d" height="512"/>' % (name, 16 * SHEET), " </tileset>"]
    for mark, first, _shift in MARKS:
        out += [' <tileset firstgid="%d" name="%s" tilewidth="16" tileheight="16" tilecount="3" columns="3">' % (first, mark),
                '  <image source="../look/%s.png" width="48" height="16"/>' % mark, " </tileset>"]
    n = 0

    def layer(label, values, extra="", properties=()):
        nonlocal n
        n += 1
        out.append(' <layer id="%d" name="%s" width="%d" height="%d"%s>' % (n, label, width, height, extra))
        if properties:
            out.append("  <properties>")
            out.extend('   <property name="%s" value="%s"/>' % p for p in properties)
            out.append("  </properties>")
        out.append('  <data encoding="csv">\n%s\n</data>\n </layer>' % _csv(values, width))

    for i, x in enumerate(m.layers):
        layer(names[i], [(c & B.CELL) + 1 for c in x.cells], properties=[("moves", "$%04X" % x.mode)])
    for i, x in enumerate(m.layers):
        for mark, first, shift in MARKS:
            values = [c >> shift & 3 for c in x.cells]
            if any(values):
                if i != MAIN:
                    raise MapError("%s in a layer that is not main" % mark)
                layer(mark, [v and first + v - 1 for v in values], ' opacity="0.5"' + ("" if mark == "walls" else ' visible="0"'))
    out.append("</map>")
    return "\n".join(out) + "\n"


def _properties(node, what):
    out = {}
    for p in node.findall("properties/property"):
        out[p.get("name")] = p.get("value") if p.get("value") is not None else (p.text or "")
    return out


def _cells(node, label, width, height):
    if (node.get("width"), node.get("height")) != (str(width), str(height)):
        raise MapError("layer %s is %s x %s, the map %d x %d" % (label, node.get("width"), node.get("height"), width, height))
    data = node.find("data")
    if data is None or data.get("encoding") != "csv" or data.get("compression"):
        raise MapError("layer %s must be stored as CSV" % label)
    try:
        values = [int(v) for v in (data.text or "").replace("\n", "").split(",")]
    except ValueError:
        raise MapError("layer %s: something in the list is no number" % label) from None
    if len(values) != width * height:
        raise MapError("layer %s has %d cells, not %d x %d" % (label, len(values), width, height))
    return values


def parse(text, name):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise MapError("no TMX file: %s" % e) from None
    if root.tag != "map" or root.get("infinite", "0") != "0" or root.get("orientation") != "orthogonal":
        raise MapError("no map of fixed size with square tiles")
    width, height = (number(root.get(k) or "", 255, k, 1) for k in ("width", "height"))
    if width * height > B.MAX_CELLS:
        raise MapError("%d x %d cells: a map has at most %d" % (width, height, B.MAX_CELLS))
    firsts = {t.get("name"): t.get("firstgid") for t in root.findall("tileset")}
    for label, first in [("metatiles", 1)] + [(mark, f) for mark, f, _ in MARKS]:
        if firsts.get(label, str(first)) != str(first):
            raise MapError("the numbers of tileset %s must begin with %d, not %s" % (label, first, firsts[label]))
    values = _properties(root, "map")
    registers = bytes(number(values.get(n) or "", 255, "property %s of the map" % n) for n in B.REGISTERS)
    names, marks = layer_names(name), {m[0]: m[1:] for m in MARKS}
    layers, found = {}, {}
    for node in root.findall("layer"):
        label = node.get("name")
        if label not in names and label not in marks:
            raise MapError("there is no layer %s; the names are %s" % (label, ", ".join(names + tuple(marks))))
        if label in found:
            raise MapError("layer %s is there twice" % label)
        found[label] = _cells(node, label, width, height)
        if label in names:
            for i, v in enumerate(found[label]):
                if not 0 <= v <= 1024:
                    raise MapError("layer %s, column %d, row %d: %d is no metatile (1 to 1024; tiles can not be turned)" % (label, i % width, i // width, v))
            mode = number(_properties(node, label).get("moves") or "", 0xFFFF, "property moves of layer %s" % label)
            layers[names.index(label)] = B.Layer(mode, width, height, [max(v - 1, 0) for v in found[label]])
    count = 1 if names is FURTHER else 2
    if sorted(layers) != list(range(max(count, len(layers)))):
        raise MapError("the layers %s must be there" % " and ".join(names[:count]))
    for label, (first, shift) in marks.items():
        if label not in found:
            continue
        if MAIN not in layers:
            raise MapError("layer %s belongs to layer main, which is not there" % label)
        cells = layers[MAIN].cells
        for i, v in enumerate(found[label]):
            if v and not first <= v < first + 3:
                raise MapError("layer %s, column %d, row %d: %d is not in %d to %d" % (label, i % width, i // width, v, first, first + 2))
            if v:
                cells[i] |= (v - first + 1) << shift
    return B.Map(registers, [layers[i] for i in sorted(layers)])


def save(path, m, name):
    write(path, show(m, name))


def load(path, name):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    with At(path):
        return parse(text.encode("utf-8"), name)
