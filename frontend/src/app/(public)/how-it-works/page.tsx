import type { Metadata } from "next";
import { Prose } from "@/components/layout/prose";
import { ButtonLink } from "@/components/ui/button";

export const metadata: Metadata = { title: "How it works" };

export default function HowItWorks() {
  return (
    <Prose
      title="How CardMetric works"
      intro="Every number comes from a card's published terms and simple arithmetic you can check line by line."
    >
      <h2>Predict: which card should I use?</h2>
      <p>
        Tell CardMetric which card types you hold and what you&apos;re about to buy. For each card it looks up
        the rules in force on that date, checks offers, limits and exclusions, and gives three answers:
      </p>
      <ul>
        <li>
          <strong>Best immediate price:</strong> what you pay now, after discounts and fees.
        </li>
        <li>
          <strong>Highest expected reward:</strong> cashback plus what the points are realistically worth.
        </li>
        <li>
          <strong>Lowest estimated effective cost:</strong> what you pay, minus the value of the rewards.
        </li>
      </ul>
      <p>
        Points are valued at what most people can really get, after redemption fees. The highest advertised
        value is shown separately and never used by default.
      </p>
      <h2>When something isn&apos;t known</h2>
      <p>
        CardMetric doesn&apos;t guess in your favour. If a benefit depends on something it can&apos;t know, it
        leaves the benefit out, shows the possible range and says so. If your answer would change the winner,
        it asks you one question.
      </p>
      <h2>Verify: did the rewards arrive?</h2>
      <p>
        Record the purchase after you pay. When your statement comes, enter the points or cashback you
        received. CardMetric compares them with the rules of the purchase date and tests likely reasons for a
        gap, such as a monthly cap. It never claims your bank made a mistake. If the terms don&apos;t explain
        the difference, it gives you a message to send to your bank.
      </p>
      <h2>Optimize: are these the right cards?</h2>
      <p>
        Using only purchases you record and spending you declare, CardMetric shows which card fits which
        category. It suggests another card only when the extra rewards clearly beat the annual fee.
      </p>
      <h2>Where the rules come from</h2>
      <p>
        A person enters each rule from an official document, and a second person approves it. Old versions are
        kept, so a December purchase is always checked against December&apos;s rules. Cards and offers marked
        Demo are fictional and are there to try the product.
      </p>
      <div className="mt-8">
        <ButtonLink href="/register">Create account</ButtonLink>
      </div>
    </Prose>
  );
}
