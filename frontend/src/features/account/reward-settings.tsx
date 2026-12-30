"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert, Panel, PanelHeading } from "@/components/ui/surface";
import { customProblem, StylePicker } from "@/features/valuation/style-picker";
import type { User } from "@/hooks/use-session";
import { errorMessage } from "@/services/api";
import { useSaveUser } from "./profile-settings";

export function RewardStyleSettings({ user }: { user: User }) {
  const [style, setStyle] = useState(user.valuation_profile);
  const [custom, setCustom] = useState(user.custom_inr_per_point ?? "");
  const [error, setError] = useState<string>();
  const save = useSaveUser("/users/me/preferences", "PUT", ["insights", "advisor"]);
  return (
    <Panel>
      <PanelHeading>Point value</PanelHeading>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          const problem = customProblem(style, custom);
          setError(problem);
          if (!problem) {
            save.mutate({
              valuation_profile: style,
              custom_inr_per_point: style === "CUSTOM" ? custom : null,
            });
          }
        }}
      >
        <StylePicker
          value={style}
          custom={custom}
          customError={error}
          onChange={setStyle}
          onCustom={setCustom}
        />
        {save.error && (
          <Alert tone="bad" role="alert">
            {errorMessage(save.error)}
          </Alert>
        )}
        <Button type="submit" variant="secondary" loading={save.isPending}>
          Save point value
        </Button>
      </form>
    </Panel>
  );
}

const name = (key: string) => {
  const words = key.toLowerCase().replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};

/** Answers the user gave while comparing. They can be changed or forgotten here. */
export function FactSettings({ user }: { user: User }) {
  const save = useSaveUser("/users/me/facts", "PUT", ["insights", "advisor"]);
  const facts = Object.entries(user.facts).sort();
  return (
    <Panel>
      <PanelHeading>What you told us</PanelHeading>
      {save.error && (
        <Alert tone="bad" role="alert" className="mb-4">
          {errorMessage(save.error)}
        </Alert>
      )}
      {facts.length ? (
        <ul className="-my-2 divide-y divide-line">
          {facts.map(([key, value]) => (
            <li key={key} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2">
              <span>
                {name(key)}: <strong>{value ? "Yes" : "No"}</strong>
              </span>
              <span className="flex">
                <Button
                  variant="quiet"
                  disabled={save.isPending}
                  onClick={() => save.mutate({ facts: { [key]: !value } })}
                >
                  Change to {value ? "No" : "Yes"}
                  <span className="sr-only">: {name(key)}</span>
                </Button>
                <Button
                  variant="quiet"
                  disabled={save.isPending}
                  onClick={() => save.mutate({ facts: { [key]: null } })}
                >
                  Forget<span className="sr-only"> {name(key)}</span>
                </Button>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">
          Nothing yet. When a reward depends on something only you know, such as a store membership, we ask
          and remember the answer here.
        </p>
      )}
    </Panel>
  );
}
