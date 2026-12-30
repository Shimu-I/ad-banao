/** ESLint output as `file:line:column: message [Severity/rule]`, the lines scripts/verify.py reads (as oxlint's unix format). */
import { relative } from "node:path";

export default function lines(results, { cwd }) {
  return results
    .flatMap(({ filePath, messages }) =>
      messages.map(({ line = 1, column = 1, message, severity, ruleId }) => {
        const file = relative(cwd, filePath).replaceAll("\\", "/");
        const label = severity === 2 ? "Error" : "Warning";
        return `${file}:${line}:${column}: ${message.split("\n")[0]} [${label}/${ruleId ?? "parse"}]`;
      }),
    )
    .join("\n");
}
