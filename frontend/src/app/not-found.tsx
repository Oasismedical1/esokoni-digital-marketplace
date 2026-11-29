import { ButtonLink, Container } from "@/components/ui";

export default function NotFound() {
  return (
    <Container className="py-24 text-center">
      <p className="text-sm font-semibold uppercase tracking-widest text-emerald-700">404</p>
      <h1 className="mt-2 text-3xl font-extrabold">We could not find that page</h1>
      <p className="mx-auto mt-2 max-w-md text-muted">The advert may have been sold or removed, or the address may be mistyped.</p>
      <div className="mt-6 flex justify-center gap-3">
        <ButtonLink href="/">Go to the homepage</ButtonLink>
        <ButtonLink href="/search" variant="outline">
          Search adverts
        </ButtonLink>
      </div>
    </Container>
  );
}
