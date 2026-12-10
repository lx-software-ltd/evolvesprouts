export type EditableGroup = 'manager' | 'instructor' | 'user';

export type GrantCell = Record<EditableGroup, boolean> & { admin?: boolean };

const EDITABLE: EditableGroup[] = ['manager', 'instructor', 'user'];

export function applyGrantToggle(
  grants: Record<string, GrantCell>,
  key: string,
  group: EditableGroup,
  next: boolean
): Record<string, GrantCell> {
  const copy = structuredClone(grants);
  const cell = copy[key];
  if (!cell) {
    return copy;
  }
  cell[group] = next;
  if (!next && group === 'manager') {
    cell.instructor = false;
    cell.user = false;
  }
  if (next && (group === 'instructor' || group === 'user')) {
    cell.manager = true;
  }
  if (key.endsWith('.edit')) {
    const viewKey = `${key.slice(0, -'.edit'.length)}.view`;
    const view = copy[viewKey];
    if (view && cell[group]) {
      view[group] = true;
      if (group === 'instructor' || group === 'user') {
        view.manager = true;
      }
    }
  }
  if (key.endsWith('.view')) {
    const editKey = `${key.slice(0, -'.view'.length)}.edit`;
    const edit = copy[editKey];
    if (edit) {
      for (const name of EDITABLE) {
        if (!cell[name]) {
          edit[name] = false;
        }
      }
    }
  }
  return copy;
}
