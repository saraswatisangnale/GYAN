import ReactMarkdown, { type Components } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";

/**
 * Safe Markdown renderer for model output.
 * - react-markdown does not render raw HTML (no rehype-raw), so `<script>` / `<img onerror>`
 *   in model output is shown as text, never executed.
 * - Links open in a new tab with rel="noopener noreferrer"; only http(s)/mailto are kept
 *   (react-markdown's default urlTransform strips javascript: URLs).
 */
const components: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow">
      {children}
    </a>
  ),
};

export function Markdown({ text }: { text: string }) {
  return (
    <div className="prose-aether">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeHighlight, { detect: true, ignoreMissing: true }]]}
        components={components}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}
