"""Approved English display names. Numerical identifiers remain unchanged."""
import re
PAIRS = [('Combinación+ previa al retorno acelerado', 'Adaptive Meng with probing (conventional return)'), ('Combination+ without probing', 'Adaptive Meng without periodic probing'), ('Meng fixed-step / Meng V/I', 'Fixed-step Meng / Meng V/I'), ('Combinación+ sin sondeo', 'Adaptive Meng without periodic probing'), ('combinación anterior', 'Meng with probing'), ('Combinación+ previa', 'Adaptive Meng with probing (conventional return)'), ('Combinación+ final', 'Adaptive Meng with probing'), ('Final Combination+', 'Adaptive Meng with probing'), ('Meng V/I original', 'Meng V/I'), ('Original Meng V/I', 'Meng V/I'), ('Meng de paso fijo', 'Fixed-step Meng'), ('Combinación base', 'Meng with probing'), ('combinación base', 'Meng with probing'), ('Base Combination', 'Meng with probing'), ('Previous probing', 'P&O with probing'), ('Meng: paso fijo', 'Fixed-step Meng'), ('Meng fixed-step', 'Fixed-step Meng'), ('Meng original', 'Meng V/I'), ('Sondeo previo', 'P&O with probing'), ('sondeo previo', 'P&O with probing'), ('Prior probing', 'P&O with probing'), ('P\\&O ajustado', 'P\\&O'), ('Combinación+', 'Adaptive Meng with probing'), ('Combination+', 'Adaptive Meng with probing'), ('P&O ajustado', 'P&O'), ('INC ajustado', 'INC'), ('Combinación', 'Meng with probing'), ('Combination', 'Meng with probing'), ('Meng V/I+', 'Adaptive Meng'), ('Meng fijo', 'Fixed-step Meng'), ('Meng: V/I', 'Meng V/I'), ('Tuned P&O', 'P&O'), ('Tuned INC', 'INC'), ('Meng+', 'Adaptive Meng')]
PATTERN = re.compile('|'.join(re.escape(a).replace(r'\ ',r'\s+') for a,b in PAIRS))
LOOKUP = dict(PAIRS)
def display(text):
    return PATTERN.sub(lambda m: LOOKUP[' '.join(m.group().split())], text)

def latex(text):
    protected = re.compile(r"\\(?:path|url|href|input|includegraphics|label|ref|cite|bibliography|bibliographystyle)\*?(?:\[[^\]]*\])?\{[^{}]*\}|\\begin\{quote\}[\s\S]*?\\end\{quote\}|``[\s\S]*?''")
    pieces=[]; last=0
    for match in protected.finditer(text):
        pieces.append(display(text[last:match.start()]).replace('P&O with probing',r'P\&O with probing'))
        pieces.append(match.group());last=match.end()
    pieces.append(display(text[last:]).replace('P&O with probing',r'P\&O with probing'))
    return ''.join(pieces)
