import { ButtonLink } from "@/components/ui/button";

const example = [
  {
    card: "Card A, with a ₹5,000 checkout offer",
    pay: "₹1,45,000",
    reward: "₹1,184.06",
    cost: "₹1,43,815.94",
    best: true,
  },
  { card: "Card C, 3% store balance", pay: "₹1,50,000", reward: "₹4,500", cost: "₹1,45,500" },
  { card: "Card B, 5X points online", pay: "₹1,50,000", reward: "₹1,875", cost: "₹1,48,125" },
];

const pillars = [
  {
    name: "Predict",
    when: "Before you pay",
    text: "Enter what you're buying. See which of your cards costs least now, earns most, and works out cheapest after rewards.",
  },
  {
    name: "Verify",
    when: "After rewards arrive",
    text: "Record the purchase, then type in what the bank credited. CardMetric checks it against the card's own terms and explains any gap.",
  },
  {
    name: "Optimize",
    when: "Over time",
    text: "See which card suits which spending, and whether another card is worth its fee. Often the answer is no.",
  },
];

const never = [
  "Card numbers, not even the last four digits",
  "CVV, OTP or PIN",
  "Bank logins",
  "Access to your email or SMS",
];

export default function Landing() {
  return (
    <>
      <section className="on-dark bg-deep text-white">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 sm:px-6 lg:grid-cols-[1fr_1.05fr] lg:items-center lg:py-20">
          <div>
            <h1 className="text-4xl leading-[1.1] font-semibold sm:text-5xl">
              Make every credit‑card purchase count
            </h1>
            <p className="mt-5 max-w-prose text-lg text-white/80">
              You already have the cards. CardMetric works out which one to use for this purchase, shows the
              arithmetic, and later checks that the rewards actually came.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <ButtonLink href="/register" variant="accent">
                Create account
              </ButtonLink>
              <ButtonLink
                href="/how-it-works"
                variant="quiet"
                className="border border-white/40 text-white hover:bg-white/10"
              >
                See how it works
              </ButtonLink>
            </div>
          </div>
          <figure className="rounded-xl bg-surface p-5 text-ink shadow-2xl sm:p-6">
            <figcaption className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
              <span className="font-semibold">A phone for ₹1,50,000, bought online</span>
              <span className="text-sm text-muted">Example with sample cards</span>
            </figcaption>
            <ol className="space-y-3">
              {example.map((row) => (
                <li
                  key={row.card}
                  className={`rounded-lg border p-4 ${row.best ? "border-brand bg-brand-soft" : "border-line"}`}
                >
                  <p className="font-semibold">{row.card}</p>
                  <dl className="figures mt-2 grid grid-cols-3 gap-2 text-sm">
                    <div>
                      <dt className="text-muted">Pay now</dt>
                      <dd className="font-medium">{row.pay}</dd>
                    </div>
                    <div>
                      <dt className="text-muted">Rewards worth</dt>
                      <dd className="font-medium">{row.reward}</dd>
                    </div>
                    <div>
                      <dt className="text-muted">Effective cost</dt>
                      <dd className="font-semibold">{row.cost}</dd>
                    </div>
                  </dl>
                </li>
              ))}
            </ol>
            <p className="mt-4 text-sm text-muted">
              Card C pays the most rewards, yet Card A costs less overall. If you hold the store&apos;s
              membership, Card C wins instead, so CardMetric asks.
            </p>
          </figure>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <h2 className="text-2xl font-semibold">One purchase, followed from start to finish</h2>
        <ol className="mt-6 grid gap-x-10 gap-y-8 md:grid-cols-3">
          {pillars.map((pillar) => (
            <li key={pillar.name} className="border-t-2 border-brand pt-4">
              <p className="text-sm text-muted">{pillar.when}</p>
              <h3 className="mt-1 text-xl font-semibold">{pillar.name}</h3>
              <p className="mt-2 text-muted">{pillar.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-t border-line bg-surface">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-14 sm:px-6 md:grid-cols-2">
          <div>
            <h2 className="text-2xl font-semibold">What we never ask for</h2>
            <p className="mt-3 max-w-prose text-muted">
              CardMetric isn&apos;t a wallet and doesn&apos;t make payments. It only needs to know which card
              types you hold and what you choose to record.
            </p>
          </div>
          <ul className="space-y-3">
            {never.map((item) => (
              <li key={item} className="border-b border-line pb-3 font-medium last:border-0">
                {item}
              </li>
            ))}
          </ul>
        </div>
      </section>
    </>
  );
}
