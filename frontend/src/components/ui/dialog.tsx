import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";
import { XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";

export const Dialog = DialogPrimitive.Root;

export function DialogContent({ children, ...props }: DialogPrimitive.Popup.Props) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Backdrop className="fixed inset-0 z-50 bg-foreground/40 transition-opacity duration-200 data-ending-style:opacity-0 data-starting-style:opacity-0" />
      <DialogPrimitive.Popup
        className="fixed top-1/2 left-1/2 z-50 grid max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-xl -translate-x-1/2 -translate-y-1/2 gap-4 overflow-y-auto overscroll-contain rounded-xl bg-popover p-6 text-popover-foreground shadow-xl transition-[opacity,scale] duration-200 ease-(--ease-out) outline-none data-ending-style:scale-[0.97] data-ending-style:opacity-0 data-starting-style:scale-[0.97] data-starting-style:opacity-0"
        {...props}
      >
        {children}
        <DialogPrimitive.Close
          aria-label="Cerrar"
          render={<Button variant="ghost" size="icon" className="absolute top-3 right-3" />}
        >
          <XIcon aria-hidden="true" />
        </DialogPrimitive.Close>
      </DialogPrimitive.Popup>
    </DialogPrimitive.Portal>
  );
}

export function DialogTitle(props: DialogPrimitive.Title.Props) {
  return <DialogPrimitive.Title className="pr-10 text-2xl leading-tight" {...props} />;
}

export function DialogDescription(props: DialogPrimitive.Description.Props) {
  return <DialogPrimitive.Description className="-mt-2 text-muted-foreground" {...props} />;
}
