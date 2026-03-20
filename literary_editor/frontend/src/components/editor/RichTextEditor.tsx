import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { useEffect, useRef } from "react";
import type { Node as PMNode } from "@tiptap/pm/model";
import type { ReviewIssue } from "../../stores/reviewStore";
import "./editor.css";

interface Props {
  content: string;
  onChange?: (json: string, text: string) => void;
  editable?: boolean;
  reviewIssues?: ReviewIssue[];
  activeIssueId?: string | null;
  onIssueFocus?: (issueId: string | null) => void;
}

function issueRangeToDocRange(doc: PMNode, issue: ReviewIssue): { from: number; to: number } | null {
  const [start, end] = issue.text_position;
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return null;

  let fromPos: number | null = null;
  let toPos: number | null = null;
  let remainingStart = start;
  let remainingEnd = end;

  doc.descendants((node, pos) => {
    if (!node.isText) return;
    const text = node.text ?? "";
    if (fromPos === null) {
      if (remainingStart <= text.length) {
        fromPos = pos + Math.max(remainingStart, 0);
      } else {
        remainingStart -= text.length;
      }
    }

    if (remainingEnd <= text.length) {
      toPos = pos + Math.max(remainingEnd, 0);
      return false;
    }
    remainingEnd -= text.length;
  });

  if (fromPos === null || toPos === null || toPos <= fromPos) return null;
  return { from: fromPos, to: toPos };
}

export default function RichTextEditor({
  content,
  onChange,
  editable = true,
  reviewIssues = [],
  activeIssueId = null,
  onIssueFocus,
}: Props) {
  const issuesRef = useRef<ReviewIssue[]>(reviewIssues);
  const focusHandlerRef = useRef<typeof onIssueFocus>(onIssueFocus);

  useEffect(() => {
    issuesRef.current = reviewIssues;
  }, [reviewIssues]);

  useEffect(() => {
    focusHandlerRef.current = onIssueFocus;
  }, [onIssueFocus]);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Placeholder.configure({
        placeholder: "开始写作，或者在右侧AI对话面板中让AI帮你生成内容...",
      }),
    ],
    content: tryParseContent(content),
    editable,
    onUpdate: ({ editor }) => {
      if (onChange) {
        const json = JSON.stringify(editor.getJSON());
        const text = editor.getText();
        onChange(json, text);
      }
    },
    onSelectionUpdate: ({ editor }) => {
      if (!focusHandlerRef.current || issuesRef.current.length === 0) return;
      const { from, to } = editor.state.selection;
      const hit = issuesRef.current.find((issue) => {
        const mapped = issueRangeToDocRange(editor.state.doc, issue);
        if (!mapped) return false;
        return mapped.from <= to && mapped.to >= from;
      });
      focusHandlerRef.current(hit ? hit.id : null);
    },
  });

  // Update content when switching chapters
  useEffect(() => {
    if (editor && content) {
      const parsed = tryParseContent(content);
      if (JSON.stringify(editor.getJSON()) !== JSON.stringify(parsed)) {
        editor.commands.setContent(parsed);
      }
    }
  }, [content, editor]);

  useEffect(() => {
    if (!editor || !activeIssueId) return;
    const issue = reviewIssues.find((item) => item.id === activeIssueId);
    if (!issue) return;
    const mapped = issueRangeToDocRange(editor.state.doc, issue);
    if (!mapped) return;
    editor.commands.setTextSelection(mapped);
    editor.commands.scrollIntoView();
  }, [activeIssueId, editor, reviewIssues]);

  return (
    <div className="rich-text-editor">
      <EditorContent editor={editor} />
    </div>
  );
}

function tryParseContent(content: string) {
  if (!content || content === "{}") return "";
  try {
    return JSON.parse(content);
  } catch {
    return content;
  }
}
