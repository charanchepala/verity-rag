import ChatWorkspace from "@/components/chat-workspace";

function identifier(value: unknown) {
  return typeof value === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(value) ? value : "";
}

export default async function ChatPage({ searchParams }: { searchParams: Promise<{ session?: string; document?: string }> }) {
  const params = await searchParams;
  return <ChatWorkspace sessionId={identifier(params.session)} documentId={identifier(params.document)} />;
}
