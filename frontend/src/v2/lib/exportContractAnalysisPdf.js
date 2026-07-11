import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";
import { formatDateTime } from "./formatDate";

const BRAND = "Recursive Minds";
const MARGIN = 16;
const PAGE_W = 210;
const PAGE_H = 297;
const CONTENT_W = PAGE_W - MARGIN * 2;

const C = {
  primary: [30, 64, 120],
  primarySoft: [239, 246, 255],
  ink: [15, 23, 42],
  muted: [100, 116, 139],
  line: [226, 232, 240],
  white: [255, 255, 255],
  critical: [185, 28, 28],
  criticalBg: [254, 242, 242],
  high: [194, 65, 12],
  highBg: [255, 247, 237],
  medium: [161, 98, 7],
  mediumBg: [254, 252, 232],
  low: [3, 105, 161],
  lowBg: [240, 249, 255],
};

const SEV_ORDER = { critical: 0, high: 1, medium: 2, low: 3, none: 4 };

/** Findings tables — order matches analytics UI categories. */
const FINDING_GROUPS = [
  {
    id: "legal",
    label: "Legal",
    filter: (f) => f.agent === "legal" && !f.is_missing_clause,
  },
  {
    id: "financial",
    label: "Financial",
    filter: (f) => f.agent === "financial" && !f.is_missing_clause,
  },
  {
    id: "compliance",
    label: "Compliance",
    filter: (f) => f.agent === "compliance" && !f.is_missing_clause,
  },
  {
    id: "missing",
    label: "Missing clauses",
    filter: (f) => f.is_missing_clause,
  },
];

const GROUP_ACCENT = {
  legal: [37, 99, 235],
  financial: [5, 150, 105],
  compliance: [124, 58, 237],
  missing: [217, 119, 6],
};

function sevStyle(severity) {
  const s = (severity || "none").toLowerCase();
  if (s === "critical") return { text: C.critical, bg: C.criticalBg };
  if (s === "high") return { text: C.high, bg: C.highBg };
  if (s === "medium") return { text: C.medium, bg: C.mediumBg };
  if (s === "low") return { text: C.low, bg: C.lowBg };
  return { text: C.muted, bg: [248, 250, 252] };
}

function sortBySeverity(items) {
  return [...items].sort((a, b) => (SEV_ORDER[a.severity] ?? 9) - (SEV_ORDER[b.severity] ?? 9));
}

function sanitizeFilename(name) {
  return (name || "contract")
    .replace(/\.[^.]+$/, "")
    .replace(/[^\w\s-]/g, "")
    .trim()
    .replace(/\s+/g, "-")
    .slice(0, 80);
}

function ensureSpace(doc, y, needed) {
  if (y + needed <= PAGE_H - 22) return y;
  doc.addPage();
  drawPageHeader(doc);
  return 52;
}

function drawPageHeader(doc) {
  doc.setFillColor(...C.primary);
  doc.rect(0, 0, PAGE_W, 14, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(9);
  doc.setTextColor(...C.white);
  doc.text(`${BRAND} · Contract Analysis`, MARGIN, 9);
}

function drawSectionTitle(doc, y, title) {
  doc.setFillColor(...C.primary);
  doc.rect(MARGIN, y, 3, 8, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(12);
  doc.setTextColor(...C.ink);
  doc.text(title, MARGIN + 6, y + 6);
  return y + 14;
}

function drawGroupTitle(doc, y, label, count, accent) {
  y = ensureSpace(doc, y, 16);
  doc.setFillColor(...accent);
  doc.rect(MARGIN, y, CONTENT_W, 9, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(10);
  doc.setTextColor(...C.white);
  doc.text(`${label}  (${count})`, MARGIN + 4, y + 6);
  return y + 13;
}

function findingToRow(f, clauseById) {
  const clause = clauseById[f.clause_id];
  const tags = [];
  if (f.is_weak_clause) tags.push("Weak");
  const clauseLabel = clause?.label || (f.is_missing_clause ? "Not in document" : "—");
  const clauseCell = tags.length ? `${clauseLabel} (${tags.join(", ")})` : clauseLabel;
  return [
    (f.severity || "—").toUpperCase(),
    clauseCell,
    f.rationale || "",
    f.recommendation || "—",
  ];
}

const FINDINGS_TABLE_OPTS = {
  margin: { left: MARGIN, right: MARGIN, bottom: 20 },
  head: [["Severity", "Clause", "Finding", "Recommendation"]],
  styles: {
    font: "helvetica",
    fontSize: 8,
    cellPadding: 2.5,
    lineColor: C.line,
    lineWidth: 0.1,
    textColor: C.ink,
    overflow: "linebreak",
  },
  headStyles: {
    fillColor: C.primary,
    textColor: C.white,
    fontStyle: "bold",
    fontSize: 8,
  },
  alternateRowStyles: { fillColor: [248, 250, 252] },
  columnStyles: {
    0: { cellWidth: 20, fontStyle: "bold" },
    1: { cellWidth: 32 },
    2: { cellWidth: "auto" },
    3: { cellWidth: 44 },
  },
  didParseCell: (data) => {
    if (data.section === "body" && data.column.index === 0) {
      const sev = String(data.cell.raw || "").toLowerCase();
      const { text, bg } = sevStyle(sev);
      data.cell.styles.textColor = text;
      data.cell.styles.fillColor = bg;
    }
  },
};

function drawFindingsGroupTable(doc, y, group, findings, clauseById) {
  y = drawGroupTitle(doc, y, group.label, findings.length, GROUP_ACCENT[group.id] || C.primary);

  if (findings.length === 0) {
    return drawParagraph(doc, y, "No findings in this category.", { fontSize: 9 });
  }

  autoTable(doc, {
    ...FINDINGS_TABLE_OPTS,
    startY: y,
    body: findings.map((f) => findingToRow(f, clauseById)),
  });

  return (doc.lastAutoTable?.finalY ?? y) + 10;
}

function drawParagraph(doc, y, text, opts = {}) {
  const { fontSize = 10, color = C.muted, maxW = CONTENT_W, lineGap = 4.5 } = opts;
  if (!text?.trim()) return y;
  doc.setFont("helvetica", "normal");
  doc.setFontSize(fontSize);
  doc.setTextColor(...color);
  const lines = doc.splitTextToSize(text.trim(), maxW);
  for (const line of lines) {
    y = ensureSpace(doc, y, lineGap + 2);
    doc.text(line, MARGIN, y);
    y += lineGap;
  }
  return y + 2;
}

function drawSeverityCards(doc, y, counts, overallRisk) {
  const cardW = (CONTENT_W - 9) / 4;
  const cardH = 22;
  y = ensureSpace(doc, y, cardH + 8);

  ["critical", "high", "medium", "low"].forEach((sev, i) => {
    const x = MARGIN + i * (cardW + 3);
    const { text, bg } = sevStyle(sev);
    doc.setFillColor(...bg);
    doc.setDrawColor(...C.line);
    doc.roundedRect(x, y, cardW, cardH, 2, 2, "FD");
    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    doc.setTextColor(...text);
    doc.text(String(counts[sev] ?? 0), x + cardW / 2, y + 11, { align: "center" });
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8);
    doc.setTextColor(...C.muted);
    doc.text(sev.toUpperCase(), x + cardW / 2, y + 18, { align: "center" });
  });

  y += cardH + 6;
  if (overallRisk) {
    const { text, bg } = sevStyle(overallRisk);
    doc.setFillColor(...bg);
    doc.setDrawColor(...text);
    doc.roundedRect(MARGIN, y, 52, 10, 2, 2, "FD");
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9);
    doc.setTextColor(...text);
    doc.text(`Overall: ${overallRisk}`, MARGIN + 4, y + 7);
    y += 14;
  }
  return y;
}

function drawMetaRow(doc, y, contract) {
  const items = [];
  if (contract.created_at) items.push(`Reviewed ${formatDateTime(contract.created_at)}`);
  if (contract.contract_type) items.push(contract.contract_type);
  if (contract.status) items.push(String(contract.status).replace(/_/g, " "));
  if (contract.clauses?.length) items.push(`${contract.clauses.length} clauses`);

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(...C.muted);
  doc.text(items.join("   ·   "), MARGIN, y);
  return y + 8;
}

function drawKeyRiskBlock(doc, y, risk) {
  const { text: sevText, bg } = sevStyle(risk.severity);
  const padX = 4;
  const padTop = 5;
  const padBottom = 5;
  const innerW = CONTENT_W - padX * 2;

  let label = (risk.severity || "risk").toUpperCase();
  if (risk.clause_label) label += `  ·  ${risk.clause_label}`;

  doc.setFont("helvetica", "bold");
  doc.setFontSize(8);
  const labelLines = doc.splitTextToSize(label, innerW);
  const labelLineH = 3.6;

  doc.setFont("helvetica", "bold");
  doc.setFontSize(10);
  const titleLines = doc.splitTextToSize(risk.title || "Untitled risk", innerW);
  const titleLineH = 4.4;

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  const summaryLines = risk.summary ? doc.splitTextToSize(risk.summary.trim(), innerW) : [];
  const summaryLineH = 4.1;

  const labelH = labelLines.length * labelLineH;
  const titleH = titleLines.length * titleLineH;
  const summaryH = summaryLines.length * summaryLineH;
  const gapAfterLabel = 2;
  const gapAfterTitle = summaryLines.length ? 2.5 : 0;
  const blockH = padTop + labelH + gapAfterLabel + titleH + gapAfterTitle + summaryH + padBottom;

  y = ensureSpace(doc, y, blockH + 4);

  doc.setFillColor(...bg);
  doc.setDrawColor(...C.line);
  doc.roundedRect(MARGIN, y, CONTENT_W, blockH, 2, 2, "FD");

  let cy = y + padTop;

  doc.setFont("helvetica", "bold");
  doc.setFontSize(8);
  doc.setTextColor(...sevText);
  for (const line of labelLines) {
    doc.text(line, MARGIN + padX, cy);
    cy += labelLineH;
  }
  cy += gapAfterLabel;

  doc.setFont("helvetica", "bold");
  doc.setFontSize(10);
  doc.setTextColor(...C.ink);
  for (const line of titleLines) {
    doc.text(line, MARGIN + padX, cy);
    cy += titleLineH;
  }
  cy += gapAfterTitle;

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(...C.muted);
  for (const line of summaryLines) {
    doc.text(line, MARGIN + padX, cy);
    cy += summaryLineH;
  }

  return y + blockH + 6;
}

function drawRecommendations(doc, startY, recommendations) {
  let y = startY;
  recommendations.forEach((rec, i) => {
    y = ensureSpace(doc, y, 12);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(10);
    doc.setTextColor(...C.primary);
    doc.text(`${i + 1}.`, MARGIN, y);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...C.ink);
    const lines = doc.splitTextToSize(rec, CONTENT_W - 8);
    doc.text(lines, MARGIN + 6, y);
    y += lines.length * 4.5 + 4;
  });
  return y;
}

function addFooters(doc) {
  const total = doc.internal.getNumberOfPages();
  for (let i = 1; i <= total; i++) {
    doc.setPage(i);
    doc.setDrawColor(...C.line);
    doc.line(MARGIN, PAGE_H - 14, PAGE_W - MARGIN, PAGE_H - 14);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8);
    doc.setTextColor(...C.muted);
    doc.text(`${BRAND} · Confidential analysis report`, MARGIN, PAGE_H - 9);
    doc.text(`Page ${i} of ${total}`, PAGE_W - MARGIN, PAGE_H - 9, { align: "right" });
  }
}

function buildClauseMap(clauses) {
  const map = {};
  for (const c of clauses || []) map[c.id] = c;
  return map;
}

/**
 * Generate and download a PDF report for a contract's full analysis.
 * @param {object} contract — contract detail from GET /api/contracts/:id
 */
export function exportContractAnalysisPdf(contract) {
  if (!contract) return;

  const doc = new jsPDF({ unit: "mm", format: "a4", orientation: "portrait" });
  const summary = contract.executive_summary;
  const counts = summary?.counts_by_severity || {};
  const clauseById = buildClauseMap(contract.clauses);
  const risks = sortBySeverity((contract.findings || []).filter((f) => f.is_risk));
  const keyRisks = sortBySeverity(summary?.key_risks || []);
  const recommendations = summary?.recommendations || [];

  // Cover header
  doc.setFillColor(...C.primary);
  doc.rect(0, 0, PAGE_W, 48, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(22);
  doc.setTextColor(...C.white);
  doc.text("Contract Analysis", MARGIN, 22);
  doc.setFontSize(11);
  doc.setFont("helvetica", "normal");
  const filenameLines = doc.splitTextToSize(contract.filename || "Untitled contract", CONTENT_W);
  doc.text(filenameLines[0], MARGIN, 32);
  if (filenameLines[1]) doc.text(filenameLines[1], MARGIN, 38);

  let y = 58;
  y = drawMetaRow(doc, y, contract);
  y = drawSeverityCards(doc, y, counts, summary?.overall_risk);

  // Stats row
  const missing = risks.filter((f) => f.is_missing_clause).length;
  const weak = risks.filter((f) => f.is_weak_clause).length;
  const clauseRisks = risks.length - missing - weak;
  y = ensureSpace(doc, y, 10);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(...C.muted);
  doc.text(
    `${risks.length} total findings   ·   ${clauseRisks} clause risks   ·   ${missing} missing   ·   ${weak} weak coverage`,
    MARGIN,
    y
  );
  y += 12;

  if (summary?.overview) {
    y = drawSectionTitle(doc, y, "Executive overview");
    y = drawParagraph(doc, y, summary.overview, { color: C.ink });
    y += 4;
  }

  if (keyRisks.length > 0) {
    y = drawSectionTitle(doc, y, `Key risks (${keyRisks.length})`);
    for (const risk of keyRisks) {
      y = drawKeyRiskBlock(doc, y, risk);
    }
    y += 4;
  }

  if (recommendations.length > 0) {
    y = drawSectionTitle(doc, y, `Recommendations (${recommendations.length})`);
    y = drawRecommendations(doc, y, recommendations);
    y += 6;
  }

  // Findings — grouped tables by category
  y = ensureSpace(doc, y, 20);
  y = drawSectionTitle(doc, y, `Findings (${risks.length})`);

  if (risks.length === 0) {
    drawParagraph(doc, y, "No risk findings were recorded for this contract.");
  } else {
    for (const group of FINDING_GROUPS) {
      const groupFindings = sortBySeverity(risks.filter(group.filter));
      y = drawFindingsGroupTable(doc, y, group, groupFindings, clauseById);
    }
  }

  addFooters(doc);

  const filename = `${sanitizeFilename(contract.filename)}-analysis.pdf`;
  doc.save(filename);
}
