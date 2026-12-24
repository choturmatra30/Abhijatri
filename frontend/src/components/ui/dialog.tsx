import * as React from "react"
import { cn } from "cn"
import { XIcon } from "lucide-react"
import { Slot } from "radix-ui"

import { Button } from "@/components/ui/button"
import { useLanguage } from "@/context/LanguageContext"

/**
 * Dialog on the browser's own modal <dialog> (M1-02, 5 Dec 2026). It keeps the shadcn/Radix API the
 * app uses (Dialog with open/onOpenChange, DialogTrigger and DialogClose with asChild, DialogContent,
 * DialogHeader, DialogFooter, DialogTitle, DialogDescription) but injects no <style> element: Radix's
 * scroll lock did, and the production CSP (style-src-elem 'self') blocks that. The browser makes the
 * rest of the page inert and traps focus; Escape and a click on the backdrop close it; focus returns to
 * the control that opened it; global.css stops the page scrolling while one is open.
 */

type DialogState = {
  open: boolean
  setOpen: (open: boolean) => void
  titleId: string
  descriptionId: string
  contentId: string
}

const DialogContext = React.createContext<DialogState | null>(null)

function useDialog(part: string): DialogState {
  const state = React.useContext(DialogContext)
  if (!state) throw new Error(`${part} must be used inside <Dialog>`)
  return state
}

function Dialog({
  open: controlled,
  defaultOpen = false,
  onOpenChange,
  children,
}: {
  open?: boolean
  defaultOpen?: boolean
  onOpenChange?: (open: boolean) => void
  children?: React.ReactNode
}) {
  const [uncontrolled, setUncontrolled] = React.useState(defaultOpen)
  const open = controlled ?? uncontrolled
  const setOpen = React.useCallback(
    (next: boolean) => {
      if (controlled === undefined) setUncontrolled(next)
      onOpenChange?.(next)
    },
    [controlled, onOpenChange]
  )
  const base = React.useId()
  const value = React.useMemo(
    () => ({ open, setOpen, titleId: `${base}-title`, descriptionId: `${base}-description`, contentId: `${base}-content` }),
    [open, setOpen, base]
  )
  return <DialogContext.Provider value={value}>{children}</DialogContext.Provider>
}

function DialogTrigger({
  asChild,
  onClick,
  ...props
}: React.ComponentProps<"button"> & { asChild?: boolean }) {
  const { open, setOpen, contentId } = useDialog("DialogTrigger")
  const Comp = asChild ? Slot.Root : "button"
  return (
    <Comp
      data-slot="dialog-trigger"
      type={asChild ? undefined : "button"}
      aria-haspopup="dialog"
      aria-expanded={open}
      aria-controls={open ? contentId : undefined}
      onClick={(event: React.MouseEvent<HTMLButtonElement>) => {
        onClick?.(event)
        if (!event.defaultPrevented) setOpen(true)
      }}
      {...props}
    />
  )
}

function DialogClose({
  asChild,
  onClick,
  ...props
}: React.ComponentProps<"button"> & { asChild?: boolean }) {
  const { setOpen } = useDialog("DialogClose")
  const Comp = asChild ? Slot.Root : "button"
  return (
    <Comp
      data-slot="dialog-close"
      type={asChild ? undefined : "button"}
      onClick={(event: React.MouseEvent<HTMLButtonElement>) => {
        onClick?.(event)
        if (!event.defaultPrevented) setOpen(false)
      }}
      {...props}
    />
  )
}

function DialogContent({
  className,
  children,
  showCloseButton = true,
  size = "default",
  ...props
}: React.ComponentProps<"div"> & {
  showCloseButton?: boolean
  /** `full` uses the whole window, for photos and video. */
  size?: "default" | "full"
}) {
  const { open, setOpen, titleId, descriptionId, contentId } = useDialog("DialogContent")
  const { t } = useLanguage()
  const ref = React.useRef<HTMLDialogElement>(null)
  const opener = React.useRef<HTMLElement | null>(null)

  // Open as a modal (top layer, rest of the page inert) and close in step with the state.
  React.useEffect(() => {
    const dialog = ref.current
    if (!dialog || !open) return undefined
    opener.current = document.activeElement as HTMLElement | null
    if (!dialog.open) dialog.showModal()
    return () => {
      if (dialog.open) dialog.close()
      // Back to the control that opened it, if it is still in the page.
      if (opener.current?.isConnected) opener.current.focus({ preventScroll: true })
    }
  }, [open])

  if (!open) return null
  return (
    <dialog
      ref={ref}
      id={contentId}
      data-slot="dialog-content"
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      // Escape: keep the open state in step instead of letting the browser close it alone.
      onCancel={(event) => {
        event.preventDefault()
        setOpen(false)
      }}
      // A click on the backdrop lands on the <dialog> itself, outside the inner box.
      onClick={(event) => {
        if (event.target === event.currentTarget) setOpen(false)
      }}
      className={cn("m-auto w-full rounded-lg border bg-background p-0 text-foreground shadow-lg backdrop:bg-black/50 motion-safe:animate-in motion-safe:fade-in-0 motion-safe:zoom-in-95 duration-200",
        size === "full" ? "max-w-[calc(100%-1rem)] lg:max-w-5xl max-h-[calc(100dvh-1rem)]" : "max-w-[calc(100%-2rem)] sm:max-w-lg")}
    >
      <div className={cn("relative grid gap-4 p-6", className)} {...props}>
        {children}
        {showCloseButton && (
          <button
            type="button"
            data-slot="dialog-close"
            onClick={() => setOpen(false)}
            className="absolute top-4 right-4 rounded-xs opacity-70 ring-offset-background transition-opacity hover:opacity-100 focus:ring-2 focus:ring-ring focus:ring-offset-2 focus:outline-hidden [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4"
          >
            <XIcon />
            <span className="sr-only">{t("বন্ধ করুন", "Close")}</span>
          </button>
        )}
      </div>
    </dialog>
  )
}

function DialogHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="dialog-header"
      className={cn("flex flex-col gap-2 text-center sm:text-left", className)}
      {...props}
    />
  )
}

function DialogFooter({
  className,
  showCloseButton = false,
  children,
  ...props
}: React.ComponentProps<"div"> & {
  showCloseButton?: boolean
}) {
  return (
    <div
      data-slot="dialog-footer"
      className={cn(
        "flex flex-col-reverse gap-2 sm:flex-row sm:justify-end",
        className
      )}
      {...props}
    >
      {children}
      {showCloseButton && (
        <DialogClose asChild>
          <Button variant="outline">Close</Button>
        </DialogClose>
      )}
    </div>
  )
}

function DialogTitle({ className, ...props }: React.ComponentProps<"h2">) {
  const { titleId } = useDialog("DialogTitle")
  return (
    <h2
      id={titleId}
      data-slot="dialog-title"
      className={cn("text-lg leading-none font-semibold", className)}
      {...props}
    />
  )
}

function DialogDescription({ className, ...props }: React.ComponentProps<"p">) {
  const { descriptionId } = useDialog("DialogDescription")
  return (
    <p
      id={descriptionId}
      data-slot="dialog-description"
      className={cn("text-sm text-muted-foreground", className)}
      {...props}
    />
  )
}

export {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
}
