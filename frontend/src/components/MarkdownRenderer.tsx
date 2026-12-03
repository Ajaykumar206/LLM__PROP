import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

interface MarkdownRendererProps {
  content: string;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content }) => {
  return (
    <div className="prose-crystal text-[14.5px] leading-relaxed text-slate-800 dark:text-slate-100 space-y-2.5 break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          h1: ({ children }) => <h1 className="text-lg font-bold text-slate-900 dark:text-white mt-4 mb-2 border-b border-slate-200 dark:border-slate-700/60 pb-1">{children}</h1>,
          h2: ({ children }) => <h2 className="text-base font-bold text-slate-900 dark:text-sky-300 mt-4 mb-1.5">{children}</h2>,
          h3: ({ children }) => <h3 className="text-sm font-bold text-slate-900 dark:text-cyan-300 mt-3 mb-1">{children}</h3>,
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          ul: ({ children }) => <ul className="list-disc pl-5 space-y-1">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1">{children}</ol>,
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          strong: ({ children }) => <strong className="font-semibold text-slate-950 dark:text-white">{children}</strong>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-sky-500 pl-3 py-0.5 text-slate-600 dark:text-slate-300 bg-sky-500/5 rounded-r-lg">
              {children}
            </blockquote>
          ),
          code: ({ className, children }) => {
            const isBlock = Boolean(className);
            if (isBlock) {
              return (
                <code className="block bg-slate-900 text-slate-100 dark:bg-slate-950 p-3 rounded-xl border border-slate-700/60 font-mono text-xs overflow-x-auto">
                  {children}
                </code>
              );
            }
            return (
              <code className="px-1.5 py-0.5 rounded bg-slate-200/70 dark:bg-slate-800 text-sky-700 dark:text-sky-300 font-mono text-[12.5px]">
                {children}
              </code>
            );
          },
          table: ({ children }) => (
            <div className="overflow-x-auto my-2 rounded-xl border border-slate-200 dark:border-slate-700/60">
              <table className="w-full text-xs">{children}</table>
            </div>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};
