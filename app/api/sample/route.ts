import { NextResponse } from 'next/server';
import { readFile } from 'node:fs/promises';
import path from 'node:path';

export async function GET() {
  try {
    const samplePath = path.join(
      process.cwd(),
      'public',
      'assets',
      'aistudio',
      '642B-EST-EPR-IFC-R02_3e576ae1.txt'
    );
    const content = await readFile(samplePath, 'utf8');
    return NextResponse.json({
      fileName: '642B-EST-EPR-IFC-R02.txt',
      content,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : 'Erro ao ler arquivo de amostra TQS.';
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
