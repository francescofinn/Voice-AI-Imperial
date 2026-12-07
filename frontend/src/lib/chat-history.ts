export type ChatSummary = {
  id: string;
  title: string;
  searchText: string;
  lastActivityAt: number;
};

type ChatGroup = { label: string; chats: ChatSummary[] };

const day = 24 * 60 * 60 * 1000;
const monthLabel = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric" });

export function groupChats(chats: ChatSummary[], query: string, now: number): ChatGroup[] {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = chats.filter(chat => words.every(word => chat.searchText.includes(word)));
  matches.sort((left, right) => right.lastActivityAt - left.lastActivityAt);

  const groups = new Map<string, ChatGroup>();
  for (const chat of matches) {
    const age = now - chat.lastActivityAt;
    const label = age < 7 * day ? "Previous 7 days"
      : age < 30 * day ? "Previous 30 days"
      : monthLabel.format(chat.lastActivityAt);
    const group = groups.get(label);
    if (group) group.chats.push(chat);
    else groups.set(label, { label, chats: [chat] });
  }
  return Array.from(groups.values());
}
