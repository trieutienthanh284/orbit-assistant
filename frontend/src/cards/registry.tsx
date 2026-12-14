import type { ComponentType } from "react";
import { BotChipsCard, FallbackCard, NoticeCard, TextCard } from "./basic";
import { RoomTableCard, ShowtimeListCard } from "./data";
import { ConflictWarningCard, EventCreatedCard, EventDraftCard, EventListCard, SlotOptionsCard } from "./schedule";
import type { CardProps } from "./shell";
import { ApprovalRequestCard, ProfileConfirmCard, SourceStatusCard, TaskSummaryCard } from "./system";

export { CardShell, SourceFooter, type CardProps } from "./shell";

/** Mọi type ở spec 4.5 (+ bot_chips nội bộ). Module chỉ trả JSON block; UI tự chọn component. */
export const CARD_REGISTRY: Record<string, ComponentType<CardProps>> = {
  text: TextCard,
  notice: NoticeCard,
  event_list: EventListCard,
  event_draft: EventDraftCard,
  conflict_warning: ConflictWarningCard,
  slot_options: SlotOptionsCard,
  event_created: EventCreatedCard,
  showtime_list: ShowtimeListCard,
  room_table: RoomTableCard,
  approval_request: ApprovalRequestCard,
  source_status: SourceStatusCard,
  profile_confirm: ProfileConfirmCard,
  task_summary: TaskSummaryCard,
  bot_chips: BotChipsCard,
};

export function BlockView(props: CardProps) {
  const C = CARD_REGISTRY[props.block.type] ?? FallbackCard;
  return <C {...props} />;
}
