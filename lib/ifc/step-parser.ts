export interface StepEntity {
  id: number;
  type: string;
  rawArgs: string;
  rawLine: string;
}

export interface StepFile {
  header: {
    description: string;
    fileName: string;
    timestamp: string;
    author: string;
    organization: string;
    preprocessor: string;
    originatingSystem: string;
    schema: string;
  };
  entities: Map<number, StepEntity>;
  byType: Map<string, StepEntity[]>;
}

/**
 * Decode ISO 10303-21 STEP string escape sequences such as \X\E9 -> É, \X\D4 -> Ô, \X\E7 -> ç.
 */
export function decodeStepString(input: string): string {
  if (!input) return '';
  let out = input.replace(/\\X\\([0-9A-Fa-f]{2})/g, (_, hex) => {
    const code = parseInt(hex, 16);
    return String.fromCharCode(code);
  });
  out = out.replace(/\\X2\\([0-9A-Fa-f]+)\\X0\\/g, (_, hexSeq: string) => {
    let decoded = '';
    for (let i = 0; i + 3 < hexSeq.length; i += 4) {
      decoded += String.fromCharCode(parseInt(hexSeq.slice(i, i + 4), 16));
    }
    return decoded;
  });
  out = out.replace(/''/g, "'");
  return out;
}

/**
 * Encode UTF-8 string into safe STEP ISO 10303-21 Latin-1 \X\HH escapes.
 */
export function encodeStepString(input: string): string {
  let out = '';
  for (let i = 0; i < input.length; i++) {
    const code = input.charCodeAt(i);
    if (input[i] === "'") {
      out += "''";
    } else if (code >= 32 && code <= 126) {
      out += input[i];
    } else if (code <= 255) {
      out += `\\X\\${code.toString(16).toUpperCase().padStart(2, '0')}`;
    } else {
      out += `\\X2\\${code.toString(16).toUpperCase().padStart(4, '0')}\\X0\\`;
    }
  }
  return out;
}

/**
 * Split top-level comma-separated STEP arguments respecting quotes and nested parentheses.
 */
export function splitStepArgs(rawArgs: string): string[] {
  const args: string[] = [];
  let current = '';
  let depth = 0;
  let inString = false;

  for (let i = 0; i < rawArgs.length; i++) {
    const ch = rawArgs[i];
    if (ch === "'") {
      if (inString && rawArgs[i + 1] === "'") {
        current += "''";
        i++;
        continue;
      }
      inString = !inString;
      current += ch;
    } else if (!inString) {
      if (ch === '(') {
        depth++;
        current += ch;
      } else if (ch === ')') {
        depth--;
        current += ch;
      } else if (ch === ',' && depth === 0) {
        args.push(current.trim());
        current = '';
      } else {
        current += ch;
      }
    } else {
      current += ch;
    }
  }
  if (current.trim().length > 0) {
    args.push(current.trim());
  }
  return args;
}

export function unquoteStepString(token: string | undefined): string {
  if (!token || token === '$') return '';
  const trimmed = token.trim();
  if (trimmed.startsWith("'") && trimmed.endsWith("'")) {
    return decodeStepString(trimmed.slice(1, -1));
  }
  return decodeStepString(trimmed);
}

export function parseRef(token: string | undefined): number | null {
  if (!token || token === '$' || token === '*') return null;
  const m = token.trim().match(/^#(\d+)$/);
  return m ? parseInt(m[1], 10) : null;
}

export function parseRefList(token: string | undefined): number[] {
  if (!token || token === '$') return [];
  const trimmed = token.trim();
  if (!trimmed.startsWith('(') || !trimmed.endsWith(')')) return [];
  const inner = trimmed.slice(1, -1).trim();
  if (!inner) return [];
  const refs: number[] = [];
  for (const part of inner.split(',')) {
    const id = parseRef(part);
    if (id !== null) refs.push(id);
  }
  return refs;
}

export function parseNumberList(token: string | undefined): number[] {
  if (!token || token === '$') return [];
  const trimmed = token.trim();
  if (!trimmed.startsWith('(') || !trimmed.endsWith(')')) return [];
  const inner = trimmed.slice(1, -1).trim();
  if (!inner) return [];
  return inner.split(',').map((s) => parseFloat(s.trim()));
}

export function parseTypedValue(token: string | undefined): string | number | boolean | null {
  if (!token || token === '$') return null;
  const t = token.trim();
  if (t.startsWith("'") && t.endsWith("'")) {
    return unquoteStepString(t);
  }
  if (t === '.T.') return true;
  if (t === '.F.') return false;
  if (t.startsWith('.') && t.endsWith('.')) return t;

  const typedMatch = t.match(/^([A-Z0-9_]+)\((.*)\)$/);
  if (typedMatch) {
    const typeName = typedMatch[1];
    const inner = typedMatch[2].trim();
    if (typeName === 'IFCBOOLEAN') {
      return inner === '.T.';
    }
    if (
      typeName === 'IFCINTEGER' ||
      typeName === 'IFCLENGTHMEASURE' ||
      typeName === 'IFCAREAMEASURE' ||
      typeName === 'IFCVOLUMEMEASURE' ||
      typeName === 'IFCPLANEANGLEMEASURE' ||
      typeName === 'IFCPRESSUREMEASURE' ||
      typeName === 'IFCREAL' ||
      typeName === 'IFCRATIOMEASURE'
    ) {
      const n = Number(inner);
      return Number.isFinite(n) ? n : inner;
    }
    if (inner.startsWith("'") && inner.endsWith("'")) {
      return unquoteStepString(inner);
    }
    return inner;
  }

  const num = Number(t);
  return Number.isFinite(num) ? num : t;
}

/**
 * Fast, read-only ISO 10303-21 (STEP) parser supporting single-line and multi-line statements.
 */
export function parseStepFile(content: string): StepFile {
  const entities = new Map<number, StepEntity>();
  const byType = new Map<string, StepEntity[]>();

  const header: StepFile['header'] = {
    description: '',
    fileName: '',
    timestamp: '',
    author: '',
    organization: '',
    preprocessor: '',
    originatingSystem: '',
    schema: 'IFC2X3',
  };

  // Strip comments and normalize line breaks cleanly
  const cleanText = content.replace(/\r\n/g, '\n').replace(/\r/g, '\n');

  const headerMatch = cleanText.match(/HEADER;([\s\S]*?)ENDSEC;/i);
  if (headerMatch) {
    const headerBody = headerMatch[1];
    const descM = headerBody.match(/FILE_DESCRIPTION\s*\(\s*\(([^)]*)\)/i);
    if (descM) header.description = unquoteStepString(descM[1].split(',')[0]);

    const nameM = headerBody.match(/FILE_NAME\s*\(([\s\S]*?)\);/i);
    if (nameM) {
      const args = splitStepArgs(nameM[1]);
      header.fileName = unquoteStepString(args[0]);
      header.timestamp = unquoteStepString(args[1]);
      header.author = unquoteStepString(args[2]?.replace(/^\(|\)$/g, '').split(',')[0]);
      header.organization = unquoteStepString(args[3]?.replace(/^\(|\)$/g, '').split(',')[0]);
      header.preprocessor = unquoteStepString(args[4]);
      header.originatingSystem = unquoteStepString(args[5]);
    }

    const schemaM = headerBody.match(/FILE_SCHEMA\s*\(\s*\(([^)]*)\)/i);
    if (schemaM) header.schema = unquoteStepString(schemaM[1].split(',')[0]) || 'IFC2X3';
  }

  const dataStart = cleanText.indexOf('DATA;');
  const dataEnd = cleanText.lastIndexOf('ENDSEC;');
  const dataSection =
    dataStart !== -1 && dataEnd > dataStart ? cleanText.slice(dataStart + 5, dataEnd) : cleanText;

  // Fast line-oriented scan that also handles multi-line statements if a line doesn't end with ';'
  const lines = dataSection.split('\n');
  let buffer = '';

  const processStatement = (stmt: string) => {
    const trimmed = stmt.trim();
    if (!trimmed.startsWith('#')) return;
    const eqIdx = trimmed.indexOf('=');
    if (eqIdx === -1) return;
    const id = parseInt(trimmed.slice(1, eqIdx).trim(), 10);
    if (!Number.isFinite(id)) return;

    const rest = trimmed.slice(eqIdx + 1).trim();
    const openIdx = rest.indexOf('(');
    const closeIdx = rest.lastIndexOf(')');
    if (openIdx === -1 || closeIdx === -1) return;

    const type = rest.slice(0, openIdx).trim().toUpperCase();
    const rawArgs = rest.slice(openIdx + 1, closeIdx);

    const entity: StepEntity = {
      id,
      type,
      rawArgs,
      rawLine: trimmed.endsWith(';') ? trimmed : `${trimmed};`,
    };
    entities.set(id, entity);
    let bucket = byType.get(type);
    if (!bucket) {
      bucket = [];
      byType.set(type, bucket);
    }
    bucket.push(entity);
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line || line.startsWith('/*')) continue;
    if (!buffer) {
      if (line.endsWith(';')) {
        processStatement(line);
      } else {
        buffer = line;
      }
    } else {
      buffer += ' ' + line;
      if (line.endsWith(';')) {
        processStatement(buffer);
        buffer = '';
      }
    }
  }
  if (buffer) {
    processStatement(buffer);
  }

  return { header, entities, byType };
}
