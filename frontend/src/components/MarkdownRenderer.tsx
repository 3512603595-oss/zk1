import { useRef, useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import { Check, Copy } from "lucide-react";
import type { Citation } from "../types";

interface MarkdownRendererProps {
  content: string;
  annotations?: Citation[] | null;
}

function extractLanguage(children: ReactNode): string | null {
  if (children && typeof children === "object" && "props" in children) {
    const className = (children as { props?: { className?: unknown } }).props?.className;
    if (typeof className === "string") {
      const match = className.match(/language-([\w+-]+)/);
      if (match) return match[1];
    }
  }
  return null;
}

function CodeBlock({ children, language }: { children?: ReactNode; language: string | null }) {
  const preRef = useRef<HTMLPreElement>(null);
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    const text = preRef.current?.innerText ?? "";
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // 忽略剪贴板错误
    }
  };

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-gray-100 bg-[#f6f8fa]">
      <div className="flex items-center justify-between px-3 py-1.5 text-[11px] text-gray-400">
        <span className="uppercase tracking-wide">{language ?? "code"}</span>
        <button
          type="button"
          onClick={copy}
          className="flex items-center gap-1 rounded px-1.5 py-0.5 text-gray-400 transition hover:bg-gray-200/60 hover:text-gray-600"
        >
          {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
          {copied ? "已复制" : "复制"}
        </button>
      </div>
      <pre ref={preRef} className="overflow-x-auto p-4 pt-1 text-[13px] leading-6 text-gray-800">
        {children}
      </pre>
    </div>
  );
}

export function MarkdownRenderer({ content }: MarkdownRendererProps) {
  return (
    <div className="md-content">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight]}
        components={{
          pre: ({ children }) => <CodeBlock language={extractLanguage(children)}>{children}</CodeBlock>,
          code: ({ className, children }) => {
            const text = String(children ?? "");
            const isBlock = /language-/.test(className ?? "") || text.endsWith("\n");
            if (isBlock) {
              return <code className={className}>{children}</code>;
            }
            return (
              <code className="rounded bg-gray-100 px-1.5 py-0.5 text-[0.9em] text-[#c7254e]">
                {children}
              </code>
            );
          },
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="my-3 overflow-x-auto">
              <table>{children}</table>
            </div>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
