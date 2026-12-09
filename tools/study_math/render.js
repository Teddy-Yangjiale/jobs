const studyFormulas = new Map(Object.entries(@@FORMULAS@@));
const studyMathNodes = new Map();
const studyToken = new RegExp([
  ...Array.from(studyFormulas.keys()).sort((a, b) => b.length - a.length).map(literal => {
    const escaped = literal.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&");
    const start = /^[A-Za-z0-9_]/.test(literal) ? "(?<![A-Za-z0-9_])" : "";
    const end = /[A-Za-z0-9_]$/.test(literal) ? "(?![A-Za-z0-9_])" : "";
    return start + escaped + end;
  }),
  "\\x60[^\\x60\\n]*\\x60",
  "\\|\\|",
].join("|"), "g");

function studyText(value, paragraphs = false) {
  const fragment = document.createDocumentFragment();
  let line = paragraphs ? document.createElement("p") : fragment;
  let offset = 0;
  for (const match of value.matchAll(studyToken)) {
    const raw = match[0];
    if (match.index > offset) line.append(value.slice(offset, match.index));
    if (studyFormulas.has(raw)) {
      if (!studyMathNodes.has(raw)) {
        const math = new DOMParser().parseFromString(studyFormulas.get(raw), "application/xml").documentElement;
        const wrapper = document.createElement("span");
        wrapper.className = math.getAttribute("display") === "block" ? "study-math study-math-block" : "study-math";
        wrapper.append(document.importNode(math, true));
        studyMathNodes.set(raw, wrapper);
      }
      line.append(studyMathNodes.get(raw).cloneNode(true));
    } else if (raw.startsWith("\x60")) {
      const code = document.createElement("code");
      code.textContent = raw.slice(1, -1);
      line.append(code);
    } else if (paragraphs) {
      if (line.hasChildNodes()) fragment.append(line);
      line = document.createElement("p");
    } else {
      line.append(raw);
    }
    offset = match.index + raw.length;
  }
  if (offset < value.length) line.append(value.slice(offset));
  if (paragraphs && line.hasChildNodes()) fragment.append(line);
  return fragment;
}
