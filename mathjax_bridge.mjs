import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { liteAdaptor } from "mathjax-full/js/adaptors/liteAdaptor.js";
import { RegisterHTMLHandler } from "mathjax-full/js/handlers/html.js";
import { SerializedMmlVisitor } from "mathjax-full/js/core/MmlTree/SerializedMmlVisitor.js";
import { mml2omml } from "mathml2omml";

// Register MathJax's HTML document handler before creating a document.
// MathJax v3 has no MathML output jax; serialize its internal MathML tree.
const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);

const tex = new TeX({ packages: ["base", "ams", "newcommand", "noundefined"] });
const document = mathjax.document("", { InputJax: tex });
const visitor = new SerializedMmlVisitor();

let input = "";
for await (const chunk of process.stdin) input += chunk;
const expressions = JSON.parse(input || "[]");

const output = expressions.map((expression) => {
  const math = document.convert(expression, { display: false });
  const markup = visitor.visitTree(math, document);
  return mml2omml(markup);
});

process.stdout.write(JSON.stringify(output));
