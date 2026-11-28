import { readFileSync } from "fs";
import { join } from "path";
import { BookOpen, FileText } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Alert } from "@/components/ui/Alert";

type MarkdownBlock =
  | { type: "heading"; level: number; text: string; id: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "code"; text: string }
  | { type: "table"; rows: string[][] };

const REPORT_PATH = join(process.cwd(), "..", "..", "reports", "modelos_end_to_end_detallado.md");

export default function MethodologyPage() {
  const markdown = readReport();
  const blocks = parseMarkdown(markdown);
  const headings = blocks
    .filter((block): block is Extract<MarkdownBlock, { type: "heading" }> => block.type === "heading" && block.level <= 2)
    .slice(0, 18);

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Metodologia"
        title="Modelos end to end"
        subtitle="Documento completo renderizado desde reports/modelos_end_to_end_detallado.md."
      />

      <div className="grid gap-6 xl:grid-cols-[0.32fr_0.68fr]">
        <aside className="space-y-4 xl:sticky xl:top-24 xl:self-start">
          <Card>
            <CardHeader title="Indice" subtitle="Secciones principales del reporte." />
            <nav className="space-y-2">
              {headings.map((heading) => (
                <a
                  key={heading.id}
                  href={`#${heading.id}`}
                  className="block rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-semibold text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                >
                  {heading.text}
                </a>
              ))}
            </nav>
          </Card>
          <Alert title="Fuente unica" kind="info">
            Esta pagina carga el archivo del repo en build/render. Si el reporte cambia, la pagina refleja el contenido actualizado.
          </Alert>
        </aside>

        <Card className="overflow-hidden">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
            <div className="flex items-center gap-3">
              <div className="grid h-11 w-11 place-items-center rounded-xl border border-blue-200 bg-blue-50 text-blue-700">
                <BookOpen className="h-5 w-5" />
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Reporte tecnico</p>
                <h2 className="text-xl font-black text-slate-900">Pipeline productivo y capas de modelo</h2>
              </div>
            </div>
            <Badge variant="gold">
              <FileText className="h-3 w-3" />
              Completo
            </Badge>
          </div>
          <article className="methodology-doc">
            {blocks.map((block, index) => (
              <MarkdownBlockView key={index} block={block} />
            ))}
          </article>
        </Card>
      </div>
    </div>
  );
}

function readReport() {
  try {
    return readFileSync(REPORT_PATH, "utf8");
  } catch {
    return "# Metodologia\n\nNo se pudo leer reports/modelos_end_to_end_detallado.md.";
  }
}

function parseMarkdown(markdown: string): MarkdownBlock[] {
  const lines = markdown.split(/\r?\n/);
  const blocks: MarkdownBlock[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      const code: string[] = [];
      index += 1;
      while (index < lines.length && !lines[index].startsWith("```")) {
        code.push(lines[index]);
        index += 1;
      }
      blocks.push({ type: "code", text: code.join("\n") });
      index += 1;
      continue;
    }

    const heading = /^(#{1,6})\s+(.*)$/.exec(line);
    if (heading) {
      const text = heading[2].trim();
      blocks.push({ type: "heading", level: heading[1].length, text, id: slugify(text) });
      index += 1;
      continue;
    }

    if (line.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (index < lines.length && lines[index].trim().startsWith("|")) {
        const cells = lines[index]
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((cell) => cell.trim());
        if (!cells.every((cell) => /^:?-{3,}:?$/.test(cell))) rows.push(cells);
        index += 1;
      }
      blocks.push({ type: "table", rows });
      continue;
    }

    if (/^\s*(-|\*)\s+/.test(line) || /^\s*\d+\.\s+/.test(line)) {
      const ordered = /^\s*\d+\.\s+/.test(line);
      const items: string[] = [];
      while (index < lines.length && (/^\s*(-|\*)\s+/.test(lines[index]) || /^\s*\d+\.\s+/.test(lines[index]))) {
        items.push(lines[index].replace(/^\s*(-|\*)\s+/, "").replace(/^\s*\d+\.\s+/, "").trim());
        index += 1;
      }
      blocks.push({ type: "list", ordered, items });
      continue;
    }

    const paragraph: string[] = [line.trim()];
    index += 1;
    while (
      index < lines.length &&
      lines[index].trim() &&
      !lines[index].startsWith("```") &&
      !lines[index].startsWith("#") &&
      !lines[index].trim().startsWith("|") &&
      !/^\s*(-|\*)\s+/.test(lines[index]) &&
      !/^\s*\d+\.\s+/.test(lines[index])
    ) {
      paragraph.push(lines[index].trim());
      index += 1;
    }
    blocks.push({ type: "paragraph", text: paragraph.join(" ") });
  }

  return blocks;
}

function MarkdownBlockView({ block }: { block: MarkdownBlock }) {
  if (block.type === "heading") {
    const Tag = `h${Math.min(block.level, 4)}` as keyof JSX.IntrinsicElements;
    return <Tag id={block.id}>{block.text}</Tag>;
  }
  if (block.type === "paragraph") return <p>{block.text}</p>;
  if (block.type === "code") return <pre><code>{block.text}</code></pre>;
  if (block.type === "list") {
    const List = block.ordered ? "ol" : "ul";
    return (
      <List>
        {block.items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </List>
    );
  }
  if (!block.rows.length) return null;
  const [head, ...body] = block.rows;
  return (
    <div className="overflow-x-auto">
      <table>
        <thead>
          <tr>{head.map((cell) => <th key={cell}>{cell}</th>)}</tr>
        </thead>
        <tbody>
          {body.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, cellIndex) => <td key={`${rowIndex}-${cellIndex}`}>{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function slugify(value: string) {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
