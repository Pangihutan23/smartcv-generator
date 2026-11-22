"use client";

import {
  closestCenter, DndContext, KeyboardSensor, PointerSensor, useSensor, useSensors, type DragEndEvent,
} from "@dnd-kit/core";
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ArrowDown, ArrowUp, GripVertical } from "lucide-react";
import { useId, type ReactNode } from "react";

type Row = { id: string; title: string; content: ReactNode };

export function SortableList({ rows, disabled, label, onReorder }: {
  rows: Row[]; disabled: boolean; label: string; onReorder: (ids: string[]) => void;
}) {
  const id = useId();
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const ids = rows.map((item) => item.id);
  function move(from: number, to: number) {
    if (!disabled && from >= 0 && to >= 0 && to < ids.length && from !== to) onReorder(arrayMove(ids, from, to));
  }
  function dragEnd({ active, over }: DragEndEvent) {
    if (over) move(ids.indexOf(String(active.id)), ids.indexOf(String(over.id)));
  }
  return <DndContext id={id} sensors={sensors} collisionDetection={closestCenter} onDragEnd={dragEnd}>
    <SortableContext items={ids} strategy={verticalListSortingStrategy}>
      <ul className="cv-sort-list" aria-label={label}>{rows.map((row, index) =>
        <SortableRow key={row.id} row={row} disabled={disabled || rows.length < 2}
          first={index === 0} last={index === rows.length - 1} move={(delta) => move(index, index + delta)} />
      )}</ul>
    </SortableContext>
  </DndContext>;
}

function SortableRow({ row, disabled, first, last, move }: {
  row: Row; disabled: boolean; first: boolean; last: boolean; move: (delta: number) => void;
}) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({ id: row.id, disabled });
  return <li ref={setNodeRef} className="cv-sort-row" data-dragging={isDragging || undefined}
    style={{ transform: CSS.Transform.toString(transform), transition }}>
    <button className="cv-btn cv-icon cv-drag" ref={setActivatorNodeRef} type="button" disabled={disabled}
      {...attributes} {...listeners} aria-label={"Drag " + row.title} title="Drag to reorder"><GripVertical size={18} /></button>
    <div className="cv-sort-body">{row.content}</div>
    <div className="cv-sort-arrows">
      <button className="cv-btn cv-icon" type="button" disabled={disabled || first} aria-label={"Move " + row.title + " up"} title="Move up" onClick={() => move(-1)}><ArrowUp size={15} /></button>
      <button className="cv-btn cv-icon" type="button" disabled={disabled || last} aria-label={"Move " + row.title + " down"} title="Move down" onClick={() => move(1)}><ArrowDown size={15} /></button>
    </div>
  </li>;
}

