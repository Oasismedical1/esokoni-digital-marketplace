import type { Metadata } from "next";

import { Mark } from "@/components/brand/Logo";
import { Alert, Badge, Button, Card, Container, EmptyState, Field, Input, Select, Skeleton, Spinner, Textarea } from "@/components/ui";

export const metadata: Metadata = { title: "Design system", robots: { index: false, follow: false } };

const palettes: { name: string; note: string; shades: [string, string][] }[] = [
  {
    name: "Navy",
    note: "Brand, headings, header and footer. navy-800 is the logo colour.",
    shades: [["50", "bg-navy-50"], ["100", "bg-navy-100"], ["200", "bg-navy-200"], ["400", "bg-navy-400"], ["600", "bg-navy-600"], ["800", "bg-navy-800"], ["950", "bg-navy-950"]],
  },
  {
    name: "Emerald",
    note: "Actions and success. Buttons use emerald-700 so white text stays readable; emerald-500 is the logo green.",
    shades: [["50", "bg-emerald-50"], ["100", "bg-emerald-100"], ["300", "bg-emerald-300"], ["500", "bg-emerald-500"], ["700", "bg-emerald-700"], ["800", "bg-emerald-800"], ["900", "bg-emerald-900"]],
  },
  {
    name: "Gold",
    note: "Promotions and highlights only, with navy text. Never gold text on white.",
    shades: [["50", "bg-gold-50"], ["100", "bg-gold-100"], ["300", "bg-gold-300"], ["500", "bg-gold-500"], ["600", "bg-gold-600"], ["700", "bg-gold-700"], ["900", "bg-gold-900"]],
  },
];

export default function DesignPage() {
  return (
    <Container className="space-y-10 py-10">
      <header className="flex items-center gap-4">
        <Mark className="size-14" />
        <div>
          <h1 className="text-3xl font-extrabold">ESOKONI design system</h1>
          <p className="text-muted">Stage 9.1 · colours, type and building blocks used across the website.</p>
        </div>
      </header>

      <section className="space-y-4">
        <h2 className="text-xl font-bold">Colours</h2>
        {palettes.map((p) => (
          <Card key={p.name} className="p-5">
            <p className="font-semibold">{p.name}</p>
            <p className="text-sm text-muted">{p.note}</p>
            <div className="mt-3 grid grid-cols-4 gap-2 sm:grid-cols-7">
              {p.shades.map(([label, cls]) => (
                <div key={label}>
                  <div className={`h-12 rounded-control ring-1 ring-black/5 ${cls}`} />
                  <p className="mt-1 text-xs text-muted">{label}</p>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Type</h2>
        <Card className="space-y-2 p-5">
          <p className="text-4xl font-extrabold">Discover. Advertise. Connect.</p>
          <p className="text-2xl font-bold">Toyota Premio 2015</p>
          <p className="text-xl font-extrabold text-emerald-700">UGX 32,000,000</p>
          <p className="text-base">Well kept car, one owner, all papers available. Located in Soroti.</p>
          <p className="text-sm text-muted">Individual seller · Posted 2 hours ago</p>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Buttons</h2>
        <Card className="flex flex-wrap items-center gap-3 p-5">
          <Button>Post advert</Button>
          <Button variant="secondary">Search</Button>
          <Button variant="outline">Save</Button>
          <Button variant="ghost">Cancel</Button>
          <Button variant="gold">Promote</Button>
          <Button variant="danger">Delete</Button>
          <Button loading>Saving</Button>
          <Button size="sm">Small</Button>
          <Button size="lg">Large</Button>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Badges and messages</h2>
        <Card className="space-y-4 p-5">
          <div className="flex flex-wrap gap-2">
            <Badge tone="gold">Featured</Badge>
            <Badge tone="emerald">Verified seller</Badge>
            <Badge tone="navy">Business</Badge>
            <Badge tone="danger">Urgent</Badge>
            <Badge tone="warning">Pending review</Badge>
            <Badge>Used</Badge>
          </div>
          <Alert tone="success" title="Advertisement submitted">We will check it shortly.</Alert>
          <Alert tone="warning">Your package expires in 3 days.</Alert>
          <Alert tone="danger" title="Payment not confirmed">Check your mobile money and try again.</Alert>
          <Alert>ESOKONI staff will never ask for your PIN or password.</Alert>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Forms</h2>
        <Card className="grid gap-4 p-5 sm:grid-cols-2">
          <Field label="Title" htmlFor="d-title" required hint="Make and model, e.g. Toyota Premio 2015">
            <Input id="d-title" placeholder="What are you selling?" />
          </Field>
          <Field label="Price (UGX)" htmlFor="d-price" error="Enter a price, or choose Price on request.">
            <Input id="d-price" inputMode="numeric" error="Enter a price" />
          </Field>
          <Field label="District" htmlFor="d-district">
            <Select id="d-district" defaultValue="">
              <option value="" disabled>
                Choose a district
              </option>
              <option>Soroti</option>
              <option>Kampala</option>
            </Select>
          </Field>
          <Field label="Description" htmlFor="d-desc">
            <Textarea id="d-desc" placeholder="Condition, features, reason for selling..." />
          </Field>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Loading and empty states</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Card className="space-y-3 p-5">
            <Skeleton className="aspect-[4/3] w-full" />
            <Skeleton className="h-5 w-2/3" />
            <Skeleton className="h-4 w-1/3" />
            <Spinner />
          </Card>
          <EmptyState title="No adverts yet" text="When you post an advert it will appear here." action={<Button>Post your first advert</Button>} />
        </div>
      </section>
    </Container>
  );
}
