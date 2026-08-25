# Design (UI/UX)

This document covers the product's UI/UX: design principles, information architecture, interaction states, responsive behavior, accessibility, and the reasoning behind key decisions. (API and data-model design live in `architecture.md`.)

## 1. UI/UX principles

- **Grounding is visible, not implied.** Every answer shows its sources as chips that open the exact episode, so trust is built into the interface rather than claimed.
- **Fail closed, calmly.** When the assistant can't answer from the corpus it says so plainly and shows no sources — a non-answer never masquerades as an answer.
- **One primary action per surface.** Ask a question; everything else (sessions, provider, theme, artifacts) is peripheral and quiet.
- **A point of view, not a default.** A deep-emerald "growth" accent on quiet neutrals and an editorial serif wordmark — deliberately not the generic dark-blue chatbot look.
- **Speed is a feature the UI respects.** Latency and provider are shown per answer so local vs cloud is transparent, not confusing.

## 2. Information architecture

Three regions, left to right:

- **Session sidebar** — "New chat" and the history of real conversations; each row deletes on hover.
- **Chat column** — the conversation and the composer; the only scrolling region.
- **Artifact panel** — opens beside chat when an essay or artifact is generated; closable and re-openable.

A top bar carries the wordmark, live status dots (database, model reachability), the provider selector, and the theme toggle. Hierarchy: the conversation is primary; the sidebar and artifact panel are supporting; global controls sit in the bar.

## 3. Key interaction states

- **Empty state** — a serif prompt plus four example questions that seed a first query.
- **Composing** — auto-growing textarea; Enter sends, Shift+Enter newlines; send disabled while empty.
- **Loading** — an explicit "thinking…" indicator; the composer stays responsive.
- **Answered** — assistant message with Markdown, source chips, and a provider·latency badge.
- **Refusal** — the plain "not in the transcripts" line with no sources.
- **Artifact produced** — a short chat note plus the panel opening on the right; a "View artifact" affordance remains on the message to reopen it later.
- **Error** — a non-blocking inline banner (e.g., backend unreachable, provider down) with a readable cause.
- **Empty/lazy session** — "New chat" clears the view without creating a record; a session persists only once a message is sent.

## 4. Responsive behavior

- **Wide (desktop):** sidebar + chat + artifact side by side; artifact takes half the width.
- **Medium:** sidebar can be collapsed via the toggle to give the conversation room.
- **Narrow (mobile):** the sidebar hides behind its toggle and the artifact panel becomes full-width when open, so neither competes with the chat. The single-scroll layout keeps the composer pinned and only the message list scrolls.

## 5. Accessibility

- **Contrast:** both themes use accent and text values chosen for readable contrast on their backgrounds.
- **Keyboard:** full keyboard flow (compose, send, activate controls); visible focus rings via `:focus-visible`.
- **Semantics & labels:** icon-only controls (delete, theme, sidebar, close) carry `aria-label`s; links to sources use real anchors that open in a new tab.
- **Motion:** entrance animation is disabled under `prefers-reduced-motion`.
- **Theme:** respects the OS `prefers-color-scheme` on first visit, then remembers the user's choice; theme is applied before paint to avoid a flash.

## 6. Key design decisions

- **Split-view over modal artifacts** — essays and HTML deserve room and should stay visible alongside the conversation; a modal would hide the chat and break the compare-as-you-read flow.
- **Sanitized + sandboxed artifact rendering** — untrusted HTML renders in a fully sandboxed iframe after DOMPurify; the viewer states this guarantee in a footer so the safety model is legible to the user.
- **Lazy sessions** — creating a session only on first message prevents a graveyard of empty chats in the sidebar.
- **Per-answer provider/latency badge** — makes the cloud/local toggle tangible and sets expectations for local latency instead of appearing "slow" or "broken."
- **CSS-variable theming** — one token set drives both themes and maps to Tailwind, so light/dark stay consistent without duplicated styles.