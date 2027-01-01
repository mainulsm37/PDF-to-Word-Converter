import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { liteAdaptor } from "mathjax-full/js/adaptors/liteAdaptor.js";
import { RegisterHTMLHandler } from "mathjax-full/js/handlers/html.js";
import { SerializedMmlVisitor } from "mathjax-full/js/core/MmlTree/SerializedMmlVisitor.js";
import { mml2omml } from "mathml2omml";

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);

const tex = new TeX({ packages: ["base", "ams", "newcommand", "noundefined"] });
const document = mathjax.document("", { InputJax: tex });
const visitor = new SerializedMmlVisitor();

let input = "";
for await (const chunk of process.stdin) input += chunk;
const expressions = JSON.parse(input || "[]");

const output = expressions.map((expression) => {
  try {
    const math = document.convert(expression, { display: false });
    const markup = visitor.visitTree(math, document);
    // MathJax represents unsupported TeX commands as merror nodes. Never
    // turn those diagnostic messages into apparently valid Word equations.
    if (/<merror\b|<mtext>.*(?:Undefined control sequence|Missing \\begin|Extra close brace)/i.test(markup)) {
      return null;
    }
    const omml = mml2omml(markup);
    if (typeof omml !== "string" || !omml.includes("oMath")) return null;
    return omml;
  } catch (error) {
    return null;
  }
});

process.stdout.write(JSON.stringify(output));
