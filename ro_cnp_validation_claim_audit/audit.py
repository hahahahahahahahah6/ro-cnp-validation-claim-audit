"""Inspect documentation and Python syntax without executing repository code."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import sys

from .phrases import CNPVALIDATION, NOCNPVALIDATION, GENERIC_NAMES, README_PROSE_BAN

MODULES = ('stdnum.ro.cnp',)
ROUTES = tuple(module + '.' + func for module in MODULES for func in ('validate', 'is_valid'))
COUNTY_CODES = frozenset(['%02d' % number for number in range(1, 49)] + ['51', '52', '70', '80', '81', '82', '83'])

def normalize(text):
    return ' '.join(text.lower().replace("n't", ' not').replace('-', ' ').split())


def claims(text):
    text = normalize(text)
    found = []
    for phrases in (NOCNPVALIDATION, CNPVALIDATION):
        hit = False
        for phrase in sorted(phrases, key=lambda p: (-len(p), p)):
            pattern = r'(?<!\w)' + re.escape(phrase) + r'(?!\w)'
            text, count = re.subn(pattern, lambda m: ' ' * len(m.group()), text)
            hit = hit or count > 0
        found.append(hit)
    return found[1], found[0]


def prose(text):
    output = []
    active = None
    for line in text.splitlines():
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if active is None:
            if marker:
                active = marker.group(1)
                output.append('')
            else:
                output.append(line)
        elif marker and marker.group(1)[0] == active[0] and len(marker.group(1)) >= len(active) and not line[marker.end():].strip():
            active = None
    return '\n'.join(output)


def _const_int(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = node.operand
        if isinstance(inner, ast.Constant) and isinstance(inner.value, int) and not isinstance(inner.value, bool):
            return -inner.value
    return None


def _subscript_index(node, wanted):
    if not isinstance(node, ast.Subscript):
        return False
    return _const_int(node.slice) in wanted


def _walk_constants(node):
    for item in ast.walk(node):
        if isinstance(item, ast.Constant):
            yield item.value


def _has_shape_13(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            operands = [node.left] + list(node.comparators)
            has_len = any(isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == 'len' for item in operands)
            has_13 = any(isinstance(item, ast.Constant) and item.value == 13 for item in operands)
            if has_len and has_13:
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            if re.search(r'(\\d|\[0-9\])\{13\}', text):
                return True
            if text.count('\\d') >= 13:
                return True
    return False


def _has_weights(tree):
    wanted = [2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9]
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple)):
            values = [_const_int(item) for item in node.elts]
            if values == wanted:
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value == '279146358279':
                return True
    return False


def _has_mod11(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            if _const_int(node.right) == 11:
                return True
    return False


def _remainder_pairs(tree):
    pairs = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                number = _const_int(key)
                if number in (0, 1, 10) and isinstance(value, ast.Constant) and isinstance(value.value, str):
                    pairs[number] = value.value
        tests = []
        bodies = []
        negated = []
        if isinstance(node, ast.If):
            tests.append(node.test)
            bodies.extend(node.body)
            bodies.extend(node.orelse)
        elif isinstance(node, ast.IfExp):
            tests.append(node.test)
            bodies.append(node.body)
            negated.append(node.orelse)
        for test in tests:
            constants = []
            negated_test = False
            if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], (ast.Eq, ast.In)):
                sides = [test.left] + list(test.comparators)
            elif isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.NotEq):
                sides = [test.left] + list(test.comparators)
                negated_test = True
            else:
                continue
            for side in sides:
                value = _const_int(side)
                if value is not None:
                    constants.append(value)
                elif isinstance(side, (ast.Tuple, ast.List)):
                    constants.extend(item for item in (_const_int(part) for part in side.elts) if item is not None)
            if not constants:
                continue
            for body in bodies:
                value = None
                if isinstance(body, ast.Assign) and isinstance(body.value, ast.Constant):
                    value = body.value.value
                elif isinstance(body, ast.Return) and isinstance(body.value, ast.Constant):
                    value = body.value.value
                elif isinstance(body, ast.Constant):
                    value = body.value
                if isinstance(value, str):
                    for constant in constants:
                        if constant in (0, 1, 10):
                            pairs[constant] = value
            if negated_test:
                for body in negated:
                    value = None
                    if isinstance(body, ast.Constant):
                        value = body.value
                    if isinstance(value, str):
                        for constant in constants:
                            if constant in (0, 1, 10):
                                pairs[constant] = value
    return pairs


def _has_remainder_mapping(tree):
    pairs = _remainder_pairs(tree)
    return pairs.get(10) == '1' and pairs.get(0) in (None, '0') and pairs.get(1) in (None, '1')


def _has_first_digit_component(tree):
    digits = set('123456789')
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        operands = [node.left] + list(node.comparators)
        first_positions = [index for index, operand in enumerate(operands) if any(_subscript_index(item, (0,)) for item in ast.walk(operand))]
        if not first_positions:
            continue
        for index, operand in enumerate(operands):
            if index in first_positions:
                continue
            for item in ast.walk(operand):
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    if set(item.value) == digits or item.value == '0':
                        return True
                if isinstance(item, (ast.List, ast.Tuple, ast.Set)):
                    values = []
                    for part in item.elts:
                        if isinstance(part, ast.Constant) and isinstance(part.value, str):
                            values.append(part.value)
                        elif isinstance(part, ast.Constant) and isinstance(part.value, int) and not isinstance(part.value, bool):
                            values.append(str(part.value))
                    if len(values) == 9 and set(values) == digits:
                        return True
                if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == 'range':
                    if [_const_int(part) for part in item.args] == [1, 10]:
                        return True
        if len(node.ops) == 2:
            constants = [item for operand in operands for item in _walk_constants(operand) if isinstance(item, int) and not isinstance(item, bool)]
            if any(item in (0, 1) for item in constants) and any(item in (9, 10) for item in constants):
                return True
    return False


def _has_date_leg(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in ('date', 'get_birth_date', 'strptime'):
                return True
            if isinstance(func, ast.Attribute) and func.attr in ('date', 'get_birth_date', 'strptime'):
                return True
        if isinstance(node, ast.Compare):
            operands = [node.left] + list(node.comparators)
            for operand in operands:
                for item in ast.walk(operand):
                    if isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Slice):
                        if (_const_int(item.slice.lower), _const_int(item.slice.upper)) in ((3, 5), (5, 7)):
                            constants = [value for part in operands for value in _walk_constants(part) if isinstance(value, int) and not isinstance(value, bool)]
                            if 12 in constants or 31 in constants:
                                return True
        if isinstance(node, ast.Dict):
            keys = [item.value for item in node.keys if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            values = [item.value for item in node.values if isinstance(item, ast.Constant) and isinstance(item.value, int)]
            if set(keys) == set('123456') and set(values) <= {1800, 1900, 2000}:
                return True
    return False


def _has_county_leg(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id == 'get_county':
                return True
            if isinstance(func, ast.Attribute) and func.attr == 'get_county':
                return True
        if isinstance(node, (ast.Dict, ast.Set, ast.List, ast.Tuple)):
            items = node.keys if isinstance(node, ast.Dict) else node.elts
            values = [item.value for item in items if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            if len([value for value in values if value in COUNTY_CODES]) >= 20:
                return True
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            if _const_int(node.slice.lower) == 7 and _const_int(node.slice.upper) == 9:
                return True
        if isinstance(node, ast.Compare):
            operands = [node.left] + list(node.comparators)
            has_county_slice = False
            for operand in operands:
                for item in ast.walk(operand):
                    if isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Slice):
                        if _const_int(item.slice.lower) == 7 and _const_int(item.slice.upper) == 9:
                            has_county_slice = True
            if has_county_slice:
                constants = [value for operand in operands for value in _walk_constants(operand) if isinstance(value, int) and not isinstance(value, bool)]
                if any(value in (48, 51, 52, 70, 80, 83) for value in constants):
                    return True
    return False


def _has_end_check(tree):
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        operands = [node.left] + list(node.comparators)
        for index, operand in enumerate(operands):
            if not any(_subscript_index(item, (-1, 12)) for item in ast.walk(operand)):
                continue
            for other in operands:
                if other is operand:
                    continue
                if any(isinstance(item, ast.Call) for item in ast.walk(other)):
                    return True
                if isinstance(other, ast.Name):
                    return True
    return False


def _hand_rolled(tree):
    return (_has_shape_13(tree) and _has_weights(tree) and _has_mod11(tree)
            and _has_remainder_mapping(tree) and _has_first_digit_component(tree)
            and _has_date_leg(tree) and _has_county_leg(tree)
            and _has_end_check(tree))


def evidence(source):
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    imports = {}
    definitions = set()
    bindings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            definitions.add(node.name)
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split('.')[0]
                imports[name] = alias.name if alias.asname else alias.name.split('.')[0]
                if alias.name == 'stdnum.ro' and not alias.asname:
                    imports['ro'] = 'stdnum.ro'
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                if alias.name != '*':
                    imports[alias.asname or alias.name] = node.module + '.' + alias.name
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
            targets = [node.target]
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            targets = [item.optional_vars for item in node.items if item.optional_vars]
        for target in targets:
            bindings.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name))
    shadows = definitions | bindings
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id not in shadows:
            route = imports.get(func.id, '')
            name = route.rsplit('.', 1)[-1]
            if name not in definitions and (route in ROUTES or ('.' in route and name in GENERIC_NAMES)):
                return True
        elif isinstance(func, ast.Attribute) and func.attr not in definitions:
            base = func.value
            parts = []
            while isinstance(base, ast.Attribute):
                parts.insert(0, base.attr)
                base = base.value
            if isinstance(base, ast.Name):
                if base.id in imports and base.id in shadows:
                    continue
                route = '.'.join([imports.get(base.id, '')] + parts).strip('.')
            else:
                route = ''
            if func.attr in GENERIC_NAMES:
                return True
            if route in MODULES and func.attr in ('validate', 'is_valid'):
                return True
    return _hand_rolled(tree)


def audit(root, ignore=()):
    root = Path(root)
    if root.is_symlink() or not root.is_dir() or not os.access(root, os.R_OK | os.X_OK):
        raise OSError('invalid or unreadable directory: ' + str(root))
    positive = negative = production = testing = False
    documents, sources = [], []
    def raise_error(error):
        raise error
    def ignored(path):
        return any(path.startswith(prefix) for prefix in ignore)
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=raise_error):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if not (base / d).is_symlink() and not ignored((base / d).relative_to(root).as_posix()))
        for name in sorted(files):
            path = base / name
            rel = path.relative_to(root)
            if path.is_symlink() or ignored(rel.as_posix()):
                continue
            parts = rel.parts
            if (len(parts) == 1 and name == 'README.md') or (name.endswith('.md') and 'docs' in parts[:-1]):
                documents.append(rel.as_posix())
                for paragraph in re.split(r'\n\s*\n', prose(path.read_text(encoding='utf-8'))):
                    yes, no = claims(paragraph)
                    positive = positive or yes
                    negative = negative or no
            elif name.endswith('.py'):
                sources.append(rel.as_posix())
                if any(p in ('fixtures', 'docs', 'examples') for p in parts[:-1]):
                    continue
                is_test = 'tests' in parts[:-1] or name.startswith('test_') or name.endswith('_test.py')
                found = evidence(path.read_text(encoding='utf-8'))
                if is_test:
                    testing = testing or found
                else:
                    production = production or found
    findings = []
    if positive and not production:
        findings.append({'id': 'documented-cnp-validation-claim-false', 'severity': 'MEDIUM' if testing else 'HIGH', 'message': 'Evidence occurs only in tests.' if testing else 'No production evidence found.'})
    if negative and production:
        findings.append({'id': 'documented-no-cnp-validation-claim-false', 'severity': 'HIGH', 'message': 'Production evidence contradicts the negative claim.'})
    return {'findings': findings, 'production_evidence': production, 'test_evidence': testing, 'documents': documents, 'source_files': sources}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, self.prog + ': error: ' + message + '\n')


def main(argv=None):
    parser = Parser(prog='ro-cnp-validation-claim-audit')
    parser.add_argument('--version', action='version', version='0.1.0')
    sub = parser.add_subparsers(dest='command', required=True, parser_class=Parser)
    command = sub.add_parser('audit')
    command.add_argument('repo', nargs='?', default='.')
    command.add_argument('--json', action='store_true')
    command.add_argument('--verbose', action='store_true')
    command.add_argument('--ignore', action='append', default=[])
    command.add_argument('--fail-on', choices=('high', 'medium'), default='high')
    args = parser.parse_args(argv)
    try:
        result = audit(args.repo, args.ignore)
    except (OSError, UnicodeError) as exc:
        print('error: ' + str(exc), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for item in result['findings']:
            print(item['severity'] + ' ' + item['id'] + ': ' + item['message'])
        if not result['findings']:
            print('PASS')
        if args.verbose:
            print('Documents: ' + str(len(result['documents'])) + '; Python files: ' + str(len(result['source_files'])))
    return 2 if any(item['severity'] == 'HIGH' or args.fail_on == 'medium' for item in result['findings']) else 0
