import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { SerializedMmlVisitor } from "mathjax-full/js/core/MmlTree/SerializedMmlVisitor.js";
import { STATE } from "mathjax-full/js/core/MathItem.js";
import { mml2omml } from "mathml2omml";

// MathJax v3 has no MathML output jax. Serialize its internal MathML tree.
const tex = new TeX({ packages: ["base", "ams", "newcommand", "noundefined"] });
const html = mathjax.document("", { InputJax: tex });
const visitor = new SerializedMmlVisitor();

let input = "";
for await (const chunk of process.stdin) input += chunk;
const expressions = JSON.parse(input || "[]");

const output = expressions.map((expression) => {
  const math = html.convert(expression, {
    display: false,
    end: STATE.CONVERT,
  });
  const markup = visitor.visitTree(math, html);
  return mml2omml(markup);
});

process.stdout.write(JSON.stringify(output));
