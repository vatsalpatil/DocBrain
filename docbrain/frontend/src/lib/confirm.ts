/** Ask before anything is deleted or removed. `await confirmAction({...})` resolves true only if the person clicks the confirm button. */
export type ConfirmOptions = { title: string; message?: string; confirmLabel?: string; danger?: boolean }
type Pending = ConfirmOptions & { resolve: (ok: boolean) => void }

let listener: ((p: Pending | null) => void) | null = null
export const onConfirmRequest = (fn: (p: Pending | null) => void) => { listener = fn; return () => { listener = null } }

export function confirmAction(opts: ConfirmOptions): Promise<boolean> {
  if (!listener) return Promise.resolve(window.confirm(opts.title + (opts.message ? '\n\n' + opts.message : '')))  // fallback if the dialog host is not mounted
  return new Promise((resolve) => listener!({ ...opts, resolve: (ok) => { listener?.(null); resolve(ok) } }))
}
