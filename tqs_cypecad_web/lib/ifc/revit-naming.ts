import type { ParametricProfile as ProfileInfo } from './types';

// D2 — Nomes de família/tipo no padrão que o Revit grava no IFC exportado:
//   Name = "Família:Tipo:Id"   ObjectType = "Família:Tipo"
// Referência: D:\IA\BIM\rvt ifc.ifc (Revit 2026.2, IFC2X3).
// As famílias são nomes genéricos derivados da seção do TQS; não são famílias
// carregadas do Revit. A importação real precisa ser verificada no Revit.

const cm = (m: number) => Math.round(m * 100);

export interface FamilyType {
  family: string;
  type: string;
}

export function columnFamilyType(profile: ProfileInfo): FamilyType {
  if (profile.kind === 'RECTANGLE') {
    return {
      family: 'Pilar retangular de concreto',
      type: `${cm(profile.xDimMeters ?? 0)} x ${cm(profile.yDimMeters ?? 0)}`,
    };
  }
  if (profile.kind === 'CIRCLE') {
    return { family: 'Pilar circular de concreto', type: `Ø${cm(2 * (profile.radiusMeters ?? 0))}` };
  }
  return { family: 'Pilar de concreto', type: 'Seção personalizada' };
}

export function beamFamilyType(profile: ProfileInfo): FamilyType {
  if (profile.kind === 'RECTANGLE') {
    return {
      family: 'Viga de concreto',
      type: `${cm(profile.xDimMeters ?? 0)} x ${cm(profile.yDimMeters ?? 0)}`,
    };
  }
  return { family: 'Viga de concreto', type: 'Seção personalizada' };
}

export function slabFamilyType(thicknessMeters: number): FamilyType {
  return { family: 'Piso', type: `Laje maciça (${cm(thicknessMeters)} cm)` };
}

export function revitElementName(ft: FamilyType, expressId: number): string {
  return `${ft.family}:${ft.type}:${expressId}`;
}

export function revitObjectType(ft: FamilyType): string {
  return `${ft.family}:${ft.type}`;
}
