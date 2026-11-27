"""Minimal reader/writer for KiCad S-expression files."""


class Q(str):
    """A quoted string atom."""


def parse(text):
    tokens, i, n = [], 0, len(text)
    stack = [[]]
    while i < n:
        c = text[i]
        if c in ' \t\r\n':
            i += 1
        elif c == '(':
            stack.append([]); i += 1
        elif c == ')':
            node = stack.pop(); stack[-1].append(node); i += 1
        elif c == '"':
            j, buf = i + 1, []
            while text[j] != '"':
                if text[j] == '\\':
                    j += 1
                    buf.append({'n': '\n', 't': '\t'}.get(text[j], text[j]))
                else:
                    buf.append(text[j])
                j += 1
            stack[-1].append(Q(''.join(buf))); i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n()"':
                j += 1
            stack[-1].append(text[i:j]); i = j
    return stack[0][0]


def _atom(a):
    if isinstance(a, Q):
        return '"' + a.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(a, bool):
        return 'yes' if a else 'no'
    if isinstance(a, float):
        s = ('%.4f' % a).rstrip('0').rstrip('.')
        return '0' if s in ('-0', '') else s
    return str(a)


def dump(node, indent=0):
    if not isinstance(node, list):
        return _atom(node)
    simple = all(not isinstance(x, list) for x in node)
    if simple and len(node) < 12:
        return '(' + ' '.join(_atom(x) for x in node) + ')'
    pad = '\t' * (indent + 1)
    head = [x for x in node if not isinstance(x, list)]
    rest = [x for x in node if isinstance(x, list)]
    s = '(' + ' '.join(_atom(x) for x in head)
    for r in rest:
        s += '\n' + pad + dump(r, indent + 1)
    return s + '\n' + '\t' * indent + ')'


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


def lib_symbol(lib_path, name):
    """Return the top-level (symbol "name" ...) node from a .kicad_sym file."""
    root = parse(open(lib_path, encoding='utf-8').read())
    for s in find(root, 'symbol'):
        if s[1] == name:
            return s
    raise KeyError(name)


def symbol_pins(sym, all_syms=None):
    """Pins of a library symbol: list of (number, name, type, x, y, angle). Follows 'extends'."""
    out = []
    def walk(n):
        for x in n:
            if isinstance(x, list):
                if x and x[0] == 'pin':
                    at = first(x, 'at'); num = first(x, 'number'); nm = first(x, 'name')
                    out.append((str(num[1]), str(nm[1]), x[1], float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0))
                else:
                    walk(x)
    walk(sym)
    return out
