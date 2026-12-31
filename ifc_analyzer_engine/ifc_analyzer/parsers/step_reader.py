import re
from typing import Dict, List, Any, Optional, Tuple

class StepEntity:
    def __init__(self, express_id: int, entity_type: str, raw_params: str):
        self.express_id = express_id
        self.entity_type = entity_type.upper()
        self.raw_params = raw_params
        self._parsed_args: Optional[List[Any]] = None

    def get_arg(self, index: int) -> Any:
        args = self.get_args()
        if 0 <= index < len(args):
            return args[index]
        return None

    def get_args(self) -> List[Any]:
        if self._parsed_args is not None:
            return self._parsed_args
        self._parsed_args = parse_step_params(self.raw_params)
        return self._parsed_args

    def __repr__(self):
        return f"#{self.express_id}={self.entity_type}(...)"


def parse_step_params(params_str: str) -> List[Any]:
    """Simple STEP parameter string parser into Python types (str, int, float, list, ref)."""
    params_str = params_str.strip()
    if params_str.startswith('(') and params_str.endswith(')'):
        params_str = params_str[1:-1]
    
    tokens = []
    current = []
    depth = 0
    in_str = False
    i = 0
    length = len(params_str)
    
    while i < length:
        char = params_str[i]
        if char == "'" and (i == 0 or params_str[i-1] != '\\'):
            in_str = not in_str
            current.append(char)
        elif not in_str:
            if char in '({' :
                depth += 1
                current.append(char)
            elif char in ')}' :
                depth -= 1
                current.append(char)
            elif char == ',' and depth == 0:
                tokens.append(''.join(current).strip())
                current = []
            else:
                current.append(char)
        else:
            current.append(char)
        i += 1
        
    if current:
        tokens.append(''.join(current).strip())
        
    parsed = []
    for tok in tokens:
        parsed.append(convert_step_token(tok))
    return parsed


def convert_step_token(tok: str) -> Any:
    tok = tok.strip()
    if not tok or tok == '$':
        return None
    if tok == '.T.':
        return True
    if tok == '.F.':
        return False
    if tok.startswith("'") and tok.endswith("'"):
        # Unescape IFC string if needed
        val = tok[1:-1]
        # Basic decoding of IFC string escapes \X2\... or \X\...
        val = re.sub(r'\\X\\([A-F0-9]{2})', lambda m: bytes.fromhex(m.group(1)).decode('latin1', errors='ignore'), val)
        return val
    if tok.startswith('#') and tok[1:].isdigit():
        return int(tok[1:])
    if tok.startswith('(') and tok.endswith(')'):
        sub_tokens = parse_step_params(tok)
        return sub_tokens
    # Try Typed Measure like IFCLENGTHMEASURE(40.)
    m_typed = re.match(r'^([A-Z0-9_]+)\((.*)\)$', tok)
    if m_typed:
        type_name, val_inner = m_typed.group(1), m_typed.group(2)
        inner_conv = convert_step_token(val_inner)
        return inner_conv
    # Try numeric int/float
    try:
        if '.' in tok or 'E' in tok or 'e' in tok:
            return float(tok)
        return int(tok)
    except ValueError:
        return tok


class NativeSTEPParser:
    """Pure-Python STEP file parser for IFC2x3, IFC4, IFC4x3."""
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.header_description: List[str] = []
        self.header_name: str = ""
        self.schema: str = "IFC2X3"
        self.entities: Dict[int, StepEntity] = {}
        self.entities_by_type: Dict[str, List[StepEntity]] = {}
        self.parse()

    def parse(self):
        with open(self.file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()

        # Extract Header
        header_match = re.search(r'HEADER;\s*(.*?)\s*ENDSEC;', content, re.DOTALL)
        if header_match:
            header_str = header_match.group(1)
            schema_match = re.search(r'FILE_SCHEMA\s*\(\s*\(\s*\'([^\']+)\'', header_str)
            if schema_match:
                self.schema = schema_match.group(1).upper()
            
            name_match = re.search(r'FILE_NAME\s*\((.*?)\);', header_str, re.DOTALL)
            if name_match:
                self.header_name = name_match.group(1)

        # Extract DATA Section
        data_match = re.search(r'DATA;\s*(.*?)\s*ENDSEC;', content, re.DOTALL)
        data_str = data_match.group(1) if data_match else content

        # Fast Regex tokenizer for entity definitions: #123=TYPE(params);
        pattern = re.compile(r'#(\d+)\s*=\s*([A-Z0-9_]+)\s*\((.*?)\);', re.DOTALL)
        
        # Split or iterate matching entity definitions
        for match in pattern.finditer(data_str):
            express_id = int(match.group(1))
            entity_type = match.group(2).upper()
            raw_params = match.group(3)
            
            entity = StepEntity(express_id, entity_type, raw_params)
            self.entities[express_id] = entity
            
            if entity_type not in self.entities_by_type:
                self.entities_by_type[entity_type] = []
            self.entities_by_type[entity_type].append(entity)

    def get_by_id(self, express_id: int) -> Optional[StepEntity]:
        return self.entities.get(express_id)

    def get_by_type(self, entity_type: str) -> List[StepEntity]:
        return self.entities_by_type.get(entity_type.upper(), [])
