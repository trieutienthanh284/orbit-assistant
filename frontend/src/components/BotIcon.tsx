import {
  Bot,
  BedDouble,
  CalendarClock,
  Clapperboard,
  House,
  Send,
  Sparkles,
  type LucideProps,
} from "lucide-react";
import type { ComponentType } from "react";

const ICONS: Record<string, ComponentType<LucideProps>> = {
  send: Send,
  house: House,
  "calendar-clock": CalendarClock,
  clapperboard: Clapperboard,
  "bed-double": BedDouble,
  sparkles: Sparkles,
  bot: Bot,
};

/** Icon chức năng theo tên lucide khai báo trong manifest (không có thì dùng icon Bot). */
export function BotIcon({ name, ...props }: { name: string } & LucideProps) {
  const Icon = ICONS[name] ?? Bot;
  return <Icon {...props} />;
}
