import type { Metadata } from 'next';
import { Plus_Jakarta_Sans, Public_Sans, JetBrains_Mono } from 'next/font/google';
import './globals.css';

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ['latin'],
  weight: ['500', '600', '700'],
  variable: '--font-display',
});

const publicSans = Public_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-sans',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  weight: ['400', '500'],
  variable: '--font-mono',
});

export const metadata: Metadata = {
  title: 'TQS → CYPECAD IFC Converter',
  description:
    'Sistema de análise, reconstrução paramétrica (B-Rep para SweptSolid) e conversão não-destrutiva de arquivos IFC padrão TQS para importação automática no CYPECAD.',
  openGraph: {
    title: 'TQS → CYPECAD IFC Converter',
    description:
      'Conversor estrutural OpenBIM: transforma geometrias B-Rep do TQS em sólidos extrudados paramétricos compatíveis com CYPECAD.',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'TQS → CYPECAD IFC Converter',
    description:
      'Conversor estrutural OpenBIM: transforma geometrias B-Rep do TQS em sólidos extrudados paramétricos compatíveis com CYPECAD.',
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="pt-BR"
      className={`${plusJakarta.variable} ${publicSans.variable} ${jetbrainsMono.variable}`}
    >
      <body
        className="bg-slate-50 text-slate-900 font-sans antialiased selection:bg-blue-100 selection:text-blue-900"
        suppressHydrationWarning
      >
        {children}
      </body>
    </html>
  );
}
