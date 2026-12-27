import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { Indicator } from "@/api";
import { Button } from "@/components/ui/button";

export function Loading() {
  return (
    <p role="status" className="py-16 text-center text-muted-foreground">
      Cargando datos…
    </p>
  );
}

export function Failure({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="panel flex flex-wrap items-center gap-4 p-6">
      <TriangleAlert aria-hidden="true" className="size-5 shrink-0 text-risk" />
      <p className="min-w-0 flex-1">{message}</p>
      <Button variant="outline" onClick={onRetry}>
        Reintentar
      </Button>
    </div>
  );
}

export function ProductName({ product, children }: { product: Indicator; children?: ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-center gap-x-3">
        <a
          translate="no"
          className="font-semibold whitespace-nowrap text-primary underline-offset-4 hover:underline"
          href={`#/productos?ver=${product.product_id}`}
        >
          {product.sku}
        </a>
        {product.is_critical && (
          <span className="inline-flex items-center gap-1 text-sm font-medium text-risk">
            <TriangleAlert aria-hidden="true" className="size-3.5" />
            Crítico
          </span>
        )}
      </div>
      <p className="text-sm break-words text-muted-foreground">{children ?? product.name}</p>
    </div>
  );
}
