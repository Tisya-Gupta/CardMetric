import Link from "next/link";
import { Table } from "@/components/ui/table";
import type { Schemas } from "@/services/api";
import { StatusBadge } from "./status";

export function QueueTable({ label, items }: { label: string; items: Schemas["QueueItem"][] }) {
  return (
    <Table label={label} head={["Card", "Change", "Author", "Status"]}>
      {items.map((item) => (
        <tr key={item.id}>
          <td>
            <Link
              href={`/admin/rule-versions/${item.id}`}
              className="font-semibold text-brand hover:underline"
            >
              {item.card_name}, version {item.version_number}
            </Link>
          </td>
          <td>{item.change_summary}</td>
          <td className="whitespace-nowrap">{item.is_mine ? "You" : item.author}</td>
          <td>
            <StatusBadge status={item.status} />
          </td>
        </tr>
      ))}
    </Table>
  );
}
