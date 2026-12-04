"""Text that the PPTX intake extracts but that is probably not visible on the slide (v1.31).

The intake reads every shape's text, whatever its position or colour, and keeps doing so: such text
stays quotable. This module only *warns* about four cases, read from the slide XML without rendering:

- ``text_off_slide``: the shape's box (offset and extent, through the transforms of its groups) lies
  entirely outside the slide area (``p:sldSz`` of the presentation). Shapes without an explicit
  position (placeholders inheriting it from the layout) and rotation are not evaluated.
- ``text_hidden_shape``: the shape, or one of its groups, is marked hidden (``cNvPr hidden="1"``).
- ``text_invisible_color``: a text run has no fill (``a:noFill``, or a colour with ``alpha`` 0), or an
  explicit solid fill equal to the background behind it: the shape's own solid fill, otherwise the
  slide background (slide, layout, then master ``p:bg``). Scheme colours are resolved through the
  colour map and the theme when the theme is in the package. A colour, fill or background that cannot
  be resolved (gradient, picture, colour modifiers, table or shape styles, no explicit run colour) is
  never flagged: an unknown is not a warning.
- ``text_tiny_font``: a text run whose explicit size, after the body's ``normAutofit`` font scale, is
  below 2 pt (``sz`` < 200 hundredths of a point).

Only shape and table text is checked (chart frames are not). Deterministic, stdlib only, same XML
guards as the rest of the intake (``safe_xml``).
"""
from fractions import Fraction

from .architecture_assessment import _A, _MAX_XML_BYTES, _P, _normalize, _rels, _xml_text, safe_xml

KINDS = ('text_off_slide', 'text_hidden_shape', 'text_invisible_color', 'text_tiny_font')
TINY_FONT = 200          # hundredths of a point: below 2 pt
MAX_WARNING_TEXT = 5000  # characters of shape text kept per warning
_MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
_COLOR_TAGS = {_A + 'srgbClr', _A + 'schemeClr', _A + 'sysClr', _A + 'prstClr'}
_FILL_UNKNOWN = {_A + 'gradFill', _A + 'blipFill', _A + 'pattFill', _A + 'grpFill'}
_PRESET = {'white': 'FFFFFF', 'black': '000000'}
NONE = 'NONE'  # no fill: nothing is painted


def slide_size(z):
    """(cx, cy) of the slide area in EMU, or None when the presentation part does not declare it."""
    try:
        info = z.getinfo('ppt/presentation.xml')
    except KeyError:
        return None
    if info.file_size > _MAX_XML_BYTES:
        return None
    size = safe_xml(z.read('ppt/presentation.xml')).find(_P + 'sldSz')
    try:
        cx, cy = int(size.get('cx')), int(size.get('cy'))
    except (AttributeError, TypeError, ValueError):
        return None
    return (cx, cy) if cx > 0 and cy > 0 else None


class Parts:
    """Cache of the layout, master and theme parts of one archive (parsed once for all slides)."""

    def __init__(self, z):
        self.z, self.roots, self.links = z, {}, {}

    def root(self, name):
        if name not in self.roots:
            try:
                info = self.z.getinfo(name)
            except KeyError:
                info = None
            self.roots[name] = safe_xml(self.z.read(name)) if info is not None and info.file_size <= _MAX_XML_BYTES else None
        return self.roots[name]

    def linked(self, name, rel_type):
        key = (name, rel_type)
        if key not in self.links:
            self.links[key] = next((target for kind, target, external in _rels(self.z, name).values()
                                    if kind == rel_type and not external), None)
        return self.links[key]


class _Context:
    def __init__(self, parts, slide_name, slide_root):
        layout = parts.linked(slide_name, 'slideLayout')
        master = parts.linked(layout, 'slideMaster') if layout else None
        theme = parts.linked(master, 'theme') if master else None
        layout_root = parts.root(layout) if layout else None
        master_root = parts.root(master) if master else None
        theme_root = parts.root(theme) if theme else None
        clr_map = master_root.find(_P + 'clrMap') if master_root is not None else None
        self.clr_map = dict(clr_map.attrib) if clr_map is not None else {}
        for root in (layout_root, slide_root):
            override = root.find(_P + 'clrMapOvr/' + _A + 'overrideClrMapping') if root is not None else None
            if override is not None:
                self.clr_map = dict(override.attrib)
        self.scheme, self.bg_styles, self.fill_styles = {}, [], []
        elements = theme_root.find(_A + 'themeElements') if theme_root is not None else None
        if elements is not None:
            scheme = elements.find(_A + 'clrScheme')
            for entry in (scheme if scheme is not None else []):
                self.scheme[entry.tag.rsplit('}', 1)[-1]] = self.color(entry)
            fmt = elements.find(_A + 'fmtScheme')
            if fmt is not None:
                self.bg_styles = list(fmt.find(_A + 'bgFillStyleLst') if fmt.find(_A + 'bgFillStyleLst') is not None else [])
                self.fill_styles = list(fmt.find(_A + 'fillStyleLst') if fmt.find(_A + 'fillStyleLst') is not None else [])
        self.background = None
        for root in (slide_root, layout_root, master_root):
            bg = root.find(_P + 'cSld/' + _P + 'bg') if root is not None else None
            if bg is not None:  # the first declared background is the one shown, resolvable or not
                self.background = self._background(bg)
                break

    def color(self, holder, placeholder=None):
        """'RRGGBB', NONE (fully transparent) or None (unknown) of the colour element inside ``holder``."""
        for child in holder:
            if child.tag not in _COLOR_TAGS:
                continue
            if any(m.tag == _A + 'alpha' and m.get('val') == '0' for m in child):
                return NONE
            if any(m.tag != _A + 'alpha' for m in child):
                return None  # lumMod, tint, shade...: not computed
            local = child.tag.rsplit('}', 1)[-1]
            if local == 'srgbClr':
                value = (child.get('val') or '').upper()
            elif local == 'sysClr':
                value = (child.get('lastClr') or '').upper()
            elif local == 'prstClr':
                value = _PRESET.get(child.get('val'), '')
            else:
                name = child.get('val')
                if name == 'phClr':
                    return placeholder
                value = self.scheme.get(self.clr_map.get(name, name)) or ''
            return value if len(value) == 6 and all(c in '0123456789ABCDEF' for c in value) else None
        return None

    def fill(self, props):
        """(declared, value) of the fill of a properties element (spPr, rPr, tcPr, bgPr, defRPr)."""
        if props is None:
            return False, None
        for child in props:
            if child.tag == _A + 'noFill':
                return True, NONE
            if child.tag == _A + 'solidFill':
                return True, self.color(child)
            if child.tag in _FILL_UNKNOWN:
                return True, None
        return False, None

    def _background(self, bg):
        props = bg.find(_P + 'bgPr')
        if props is not None:
            value = self.fill(props)[1]
            return None if value == NONE else value
        ref = bg.find(_P + 'bgRef')
        if ref is None:
            return None
        try:
            idx = int(ref.get('idx'))
        except (TypeError, ValueError):
            return None
        styles, position = (self.bg_styles, idx - 1001) if idx >= 1001 else (self.fill_styles, idx - 1)
        if not 0 <= position < len(styles) or styles[position].tag != _A + 'solidFill':
            return None
        value = self.color(styles[position], placeholder=self.color(ref))
        return None if value == NONE else value


def _hidden(nv):
    props = nv.find(_P + 'cNvPr') if nv is not None else None
    return props is not None and props.get('hidden') in ('1', 'true')


def _name(nv):
    props = nv.find(_P + 'cNvPr') if nv is not None else None
    return props.get('name', '') if props is not None else ''


def _box(xfrm):
    off = xfrm.find(_A + 'off') if xfrm is not None else None
    ext = xfrm.find(_A + 'ext') if xfrm is not None else None
    try:
        return (int(off.get('x')), int(off.get('y')), int(ext.get('cx')), int(ext.get('cy')))
    except (AttributeError, TypeError, ValueError):
        return None


def _group_transform(transform, xfrm):
    """Compose the parent transform (sx, tx, sy, ty) with a group's child coordinate space."""
    box = _box(xfrm)
    child_off, child_ext = (xfrm.find(_A + 'chOff'), xfrm.find(_A + 'chExt')) if xfrm is not None else (None, None)
    if transform is None or box is None or child_off is None or child_ext is None:
        return None
    try:
        cx0, cy0, ccx, ccy = (int(child_off.get('x')), int(child_off.get('y')),
                              int(child_ext.get('cx')), int(child_ext.get('cy')))
    except (TypeError, ValueError):
        return None
    kx = Fraction(box[2], ccx) if ccx else Fraction(1)
    ky = Fraction(box[3], ccy) if ccy else Fraction(1)
    sx, tx, sy, ty = transform
    return (sx * kx, sx * (box[0] - cx0 * kx) + tx, sy * ky, sy * (box[1] - cy0 * ky) + ty)


def _off_slide(transform, box, size):
    if transform is None or box is None or size is None:
        return False
    sx, tx, sy, ty = transform
    x, y, w, h = box[0] * sx + tx, box[1] * sy + ty, box[2] * sx, box[3] * sy
    return x >= size[0] or x + w <= 0 or y >= size[1] or y + h <= 0


def _runs(ctx, body, background):
    """(invisible run texts, tiny run texts) of one text body over a known or unknown background."""
    invisible, tiny = [], []
    scale = Fraction(1)
    fit = body.find(_A + 'bodyPr/' + _A + 'normAutofit')
    if fit is not None and fit.get('fontScale'):
        try:
            scale = Fraction(int(fit.get('fontScale')), 100000)
        except ValueError:
            pass
    styles = body.find(_A + 'lstStyle')
    for paragraph in body.findall(_A + 'p'):
        props = paragraph.find(_A + 'pPr')
        level = props.get('lvl', '0') if props is not None else '0'
        defaults = [x for x in (props.find(_A + 'defRPr') if props is not None else None,
                                styles.find(_A + 'lvl' + str(int(level) + 1) + 'pPr/' + _A + 'defRPr')
                                if styles is not None and level.isdigit() else None) if x is not None]
        for run in paragraph:
            if run.tag not in (_A + 'r', _A + 'fld'):
                continue
            node = run.find(_A + 't')
            text = node.text if node is not None and node.text else ''
            if not text.strip():
                continue
            chain = [x for x in [run.find(_A + 'rPr')] + defaults if x is not None]
            value = next((v for declared, v in (ctx.fill(x) for x in chain) if declared), None)
            if value == NONE or (value is not None and background is not None and value == background):
                invisible.append(text)
            size = next((x.get('sz') for x in chain if x.get('sz')), None)
            if size is not None and size.isdigit() and int(size) * scale < TINY_FONT:
                tiny.append(text)
    return invisible, tiny


def _shape_background(ctx, shape):
    declared, value = ctx.fill(shape.find(_P + 'spPr'))
    if declared:
        return ctx.background if value == NONE else value
    ref = shape.find(_P + 'style/' + _A + 'fillRef')
    if ref is not None and ref.get('idx') not in (None, '0'):
        return None  # filled by the theme's shape style: not resolved
    return ctx.background


def _bodies(ctx, shape):
    """[(text body, background)] of a shape or of the cells of a table."""
    if shape.tag in (_P + 'sp', _P + 'cxnSp'):
        body = shape.find(_P + 'txBody')
        return [(body, _shape_background(ctx, shape))] if body is not None else []
    rows = []
    for cell in shape.iter(_A + 'tc'):
        body = cell.find(_A + 'txBody')
        if body is None:
            continue
        declared, value = ctx.fill(cell.find(_A + 'tcPr'))
        rows.append((body, (ctx.background if value == NONE else value) if declared else None))
    return rows


def text_warnings(z, slide_name, root, size, parts):
    """Warnings of one parsed slide part: [{'kind', 'shape', 'text'}] in document order (empty if none)."""
    ctx = _Context(parts, slide_name, root)
    tree = root.find(_P + 'cSld/' + _P + 'spTree')
    warnings = []

    def add(kind, shape, text):
        text = _normalize(text)
        if text:
            warnings.append({'kind': kind, 'shape': shape, 'text': text[:MAX_WARNING_TEXT]})

    def walk(parent, transform, hidden):
        for child in parent:
            if child.tag == _P + 'grpSp':
                nv = child.find(_P + 'nvGrpSpPr')
                walk(child, _group_transform(transform, child.find(_P + 'grpSpPr/' + _A + 'xfrm')), hidden or _hidden(nv))
            elif child.tag.startswith(_MC):
                walk(child, transform, hidden)
            elif child.tag in (_P + 'sp', _P + 'cxnSp', _P + 'graphicFrame'):
                frame = child.tag == _P + 'graphicFrame'
                nv = child.find(_P + ('nvGraphicFramePr' if frame else 'nvSpPr' if child.tag == _P + 'sp' else 'nvCxnSpPr'))
                text = _xml_text(child)
                if not text:
                    continue
                name = _name(nv)
                xfrm = child.find(_P + 'xfrm') if frame else child.find(_P + 'spPr/' + _A + 'xfrm')
                if _off_slide(transform, _box(xfrm), size):
                    add('text_off_slide', name, text)
                if hidden or _hidden(nv):
                    add('text_hidden_shape', name, text)
                invisible, tiny = [], []
                for body, background in _bodies(ctx, child):
                    found = _runs(ctx, body, background)
                    invisible += found[0]
                    tiny += found[1]
                if invisible:
                    add('text_invisible_color', name, ' '.join(invisible))
                if tiny:
                    add('text_tiny_font', name, ' '.join(tiny))

    if tree is not None:
        walk(tree, (Fraction(1), Fraction(0), Fraction(1), Fraction(0)), False)
    return warnings


def quote_in_warning(quote, warnings):
    """Kinds of the warnings whose text contains the (normalized) quotation."""
    needle = _normalize(quote or '')
    return sorted({w['kind'] for w in warnings if needle and needle in w['text']})
