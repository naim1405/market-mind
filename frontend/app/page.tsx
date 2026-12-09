import {
  ArrowRightIcon,
  BotIcon,
  CheckIcon,
  FileTextIcon,
  ImageIcon,
  LanguagesIcon,
  LayoutDashboardIcon,
  PackageCheckIcon,
  PlugIcon,
  ShieldCheckIcon,
  SparklesIcon,
  TruckIcon,
} from "lucide-react"
import type { Metadata } from "next"
import Link from "next/link"
import { redirect } from "next/navigation"

import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = {
  title: "Market Mind: the AI sales assistant for Facebook shops",
  description:
    "Market Mind answers Messenger chats, bargains without going below your price, takes orders and books couriers for Bangladeshi Facebook shops.",
}

const FEATURES = [
  {
    icon: LanguagesIcon,
    title: "Replies in their language",
    body: "English, বাংলা or Banglish: the assistant answers in the language the customer wrote in, politely and without pushing.",
  },
  {
    icon: ShieldCheckIcon,
    title: "Bargains, never below your price",
    body: "Set a hidden floor price per product. Good offers are accepted, low ones get a fair counter. The floor is never revealed.",
  },
  {
    icon: ImageIcon,
    title: "Shows the product",
    body: "Live stock and prices from your catalogue, with product photos sent right in the chat.",
  },
  {
    icon: FileTextIcon,
    title: "Knows your policies",
    body: "Delivery, returns, sizing and payment answers come from what you wrote. If it isn't there, it says so instead of guessing.",
  },
  {
    icon: TruckIcon,
    title: "Orders to courier in one click",
    body: "Orders arrive with address, phone and delivery charge worked out. Book parcels in bulk and track every status.",
  },
  {
    icon: PlugIcon,
    title: "Run the shop from your AI app",
    body: "Ask Claude or any MCP app what's low on stock, what sold today, or to book today's orders.",
  },
]

const STEPS = [
  {
    title: "Connect your Facebook page",
    body: "One click with Facebook. You choose which pages the assistant may answer.",
  },
  {
    title: "Add products and policies",
    body: "Import your catalogue from a CSV, set floor prices, delivery charges and your return policy.",
  },
  {
    title: "Test it, then go live",
    body: "Chat with the assistant yourself first. When you're happy, switch it on.",
  },
]

const PAINS = [
  ["“Price koto?”", "The same question, two hundred times a day."],
  ["Notebook stock", "Selling an item you ran out of yesterday."],
  ["Midnight replies", "Customers buy from whoever answers first."],
]

const OWNER_POINTS = [
  {
    icon: LayoutDashboardIcon,
    text: "Dashboard for products, orders and policies",
  },
  { icon: PackageCheckIcon, text: "Bulk courier booking with tracking ids" },
  { icon: PlugIcon, text: "MCP: works with Claude and other AI apps" },
]

const PLAN = [
  "Unlimited Messenger replies",
  "Products, orders and courier booking",
  "Policy answers from your own knowledge",
  "MCP access for your AI app",
]

// facebook's connect callback still lands on "/?facebook=…": hand it to the dashboard
export default async function LandingPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>
}) {
  const { facebook } = await searchParams
  if (typeof facebook === "string")
    redirect(`/dashboard?facebook=${encodeURIComponent(facebook)}`)

  return (
    <div className="relative min-h-svh overflow-x-clip">
      <header className="sticky top-0 z-40 border-b border-border/60 bg-background/75 backdrop-blur-md">
        <nav className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-5 sm:gap-6">
          <Link
            href="/"
            className="flex items-center gap-2 font-semibold whitespace-nowrap"
          >
            <span className="grid size-7 place-items-center bg-primary text-primary-foreground">
              <SparklesIcon className="size-4" />
            </span>
            Market Mind
          </Link>
          <div className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#features" className="hover:text-foreground">
              Features
            </a>
            <a href="#how" className="hover:text-foreground">
              How it works
            </a>
            <a href="#pricing" className="hover:text-foreground">
              Pricing
            </a>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            <Button render={<Link href="/login" />}>Log in</Button>
          </div>
        </nav>
      </header>

      <main>
        {/* hero */}
        <section className="relative">
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0 -z-10 [background-image:linear-gradient(to_right,var(--border)_1px,transparent_1px),linear-gradient(to_bottom,var(--border)_1px,transparent_1px)] [mask-image:radial-gradient(ellipse_70%_60%_at_50%_0%,black,transparent)] [background-size:48px_48px]"
          />
          <div
            aria-hidden
            className="pointer-events-none absolute -top-40 left-1/2 -z-10 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-primary/20 blur-3xl"
          />
          <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pt-16 pb-20 md:pt-24 lg:grid-cols-[1.05fr_1fr]">
            <div className="animate-in duration-700 fade-in slide-in-from-bottom-4">
              <p className="inline-flex items-center gap-2 border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-semibold tracking-widest text-primary uppercase dark:text-emerald-400">
                <BotIcon className="size-3.5" />
                For Facebook shops in Bangladesh
              </p>
              <h1 className="mt-6 text-4xl leading-[1.05] font-semibold tracking-tight text-balance sm:text-5xl lg:text-6xl">
                Your shop answers every message,{" "}
                <span className="bg-gradient-to-r from-primary to-emerald-400 bg-clip-text text-transparent">
                  even at 2 AM.
                </span>
              </h1>
              <p className="mt-6 max-w-xl text-lg text-pretty text-muted-foreground">
                Market Mind is an AI sales assistant for your Facebook page. It
                answers customers on Messenger, bargains without going below
                your price, takes the order and gets it ready for the courier.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Button size="lg" render={<Link href="/login" />}>
                  Get started
                  <ArrowRightIcon data-icon="inline-end" />
                </Button>
                <Button size="lg" variant="outline" render={<a href="#how" />}>
                  See how it works
                </Button>
              </div>
              <ul className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground">
                {["Free trial", "No card needed", "Live in an afternoon"].map(
                  (t) => (
                    <li key={t} className="flex items-center gap-1.5">
                      <CheckIcon className="size-4 text-primary" />
                      {t}
                    </li>
                  )
                )}
              </ul>
            </div>

            <ChatMockup />
          </div>
        </section>

        {/* problem */}
        <section className="border-y border-border/60 bg-muted/40">
          <div className="mx-auto grid max-w-6xl gap-px px-5 py-12 sm:grid-cols-3">
            {PAINS.map(([title, body]) => (
              <div key={title} className="px-2 py-3 sm:px-6">
                <p className="text-xl font-semibold">{title}</p>
                <p className="mt-1 text-sm text-muted-foreground">{body}</p>
              </div>
            ))}
          </div>
        </section>

        {/* features */}
        <section
          id="features"
          className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24"
        >
          <SectionHeading
            kicker="What it does"
            title="A salesperson, a stock keeper and a dispatcher. In one."
            body="Everything a busy page moderator does all day, done in seconds and always with your real stock, prices and policies."
          />
          <div className="mt-14 grid gap-px overflow-hidden border border-border bg-border sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div
                key={f.title}
                className="group relative bg-background p-7 transition-colors hover:bg-muted/40"
              >
                <span className="grid size-10 place-items-center border border-primary/30 bg-primary/10 text-primary transition-transform group-hover:-translate-y-0.5">
                  <f.icon className="size-5" />
                </span>
                <h3 className="mt-5 font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {f.body}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* bargaining spotlight */}
        <section className="relative overflow-hidden bg-zinc-950 text-white">
          <div
            aria-hidden
            className="pointer-events-none absolute -right-40 -bottom-40 size-[520px] rounded-full bg-primary/30 blur-3xl"
          />
          <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-5 py-24 lg:grid-cols-2">
            <div>
              <p className="text-xs font-semibold tracking-widest text-emerald-400 uppercase">
                Margin-safe bargaining
              </p>
              <h2 className="mt-3 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
                Customers haggle. Your margin doesn&apos;t move.
              </h2>
              <p className="mt-4 max-w-lg text-white/70">
                You set the lowest price you&apos;ll accept. The assistant never
                sees it: it only learns whether an offer is acceptable, and what
                to counter with. No one can talk it into a loss.
              </p>
            </div>
            <div className="border border-white/15 bg-white/5 p-6 backdrop-blur">
              <PriceRow label="Listed price" value="৳2,450" />
              <PriceRow label="Customer offers" value="৳1,800" muted />
              <PriceRow label="Your floor" value="hidden" lock />
              <div className="mt-5 flex items-center justify-between border border-emerald-400/40 bg-emerald-400/10 px-4 py-3">
                <span className="text-sm text-white/80">
                  Assistant counters
                </span>
                <span className="text-lg font-semibold text-emerald-400">
                  ৳2,250
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* how it works */}
        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24">
          <SectionHeading
            kicker="How it works"
            title="Live on your page in an afternoon"
            body="No code, no new app for your customers. They keep messaging your page like always."
          />
          <ol className="mt-14 grid gap-6 md:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative border border-border p-7">
                <span className="text-5xl font-semibold text-primary/25 tabular-nums">
                  0{i + 1}
                </span>
                <h3 className="mt-4 font-semibold">{s.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* owner side */}
        <section className="border-y border-border/60 bg-muted/40">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-24 lg:grid-cols-2">
            <div className="order-2 lg:order-1">
              <OwnerMockup />
            </div>
            <div className="order-1 lg:order-2">
              <p className="text-xs font-semibold tracking-widest text-primary uppercase dark:text-emerald-400">
                For the owner
              </p>
              <h2 className="mt-3 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
                Your whole shop on one screen.
              </h2>
              <p className="mt-4 text-muted-foreground">
                See what needs you first: orders to book, stock running low,
                chats answered today. Then ask your AI app the same questions in
                plain words.
              </p>
              <ul className="mt-6 space-y-3 text-sm">
                {OWNER_POINTS.map(({ icon: Icon, text }) => (
                  <li key={text} className="flex items-center gap-3">
                    <Icon className="size-4 text-primary" />
                    {text}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* pricing */}
        <section
          id="pricing"
          className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24"
        >
          <SectionHeading
            kicker="Pricing"
            title="One simple plan per page"
            body="A monthly subscription for each Facebook page you connect. Try it free on your own page first."
          />
          <div className="mx-auto mt-14 max-w-md border border-primary/40 bg-gradient-to-b from-primary/10 to-transparent p-8">
            <p className="text-sm font-semibold tracking-widest text-primary uppercase dark:text-emerald-400">
              Shop plan
            </p>
            <p className="mt-3 text-3xl font-semibold">Monthly, per page</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Cheaper than a part-time moderator.
            </p>
            <ul className="mt-6 space-y-3 text-sm">
              {PLAN.map((p) => (
                <li key={p} className="flex items-center gap-2">
                  <CheckIcon className="size-4 text-primary" />
                  {p}
                </li>
              ))}
            </ul>
            <Button
              className="mt-8 w-full"
              size="lg"
              render={<Link href="/login" />}
            >
              Get started
            </Button>
          </div>
        </section>

        {/* final cta */}
        <section className="px-5 pb-24">
          <div className="relative mx-auto max-w-6xl overflow-hidden bg-primary px-8 py-16 text-center text-primary-foreground">
            <div
              aria-hidden
              className="pointer-events-none absolute inset-0 [background-image:radial-gradient(circle_at_20%_20%,rgba(255,255,255,.18),transparent_40%),radial-gradient(circle_at_80%_80%,rgba(255,255,255,.12),transparent_40%)]"
            />
            <h2 className="relative text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
              Stop answering “price koto?” by hand.
            </h2>
            <p className="relative mx-auto mt-4 max-w-xl text-primary-foreground/80">
              Connect your page today and let Market Mind handle the next
              hundred messages.
            </p>
            <Button
              size="lg"
              variant="secondary"
              className="relative mt-8"
              render={<Link href="/login" />}
            >
              Get started
              <ArrowRightIcon data-icon="inline-end" />
            </Button>
          </div>
        </section>
      </main>

      <footer className="border-t border-border/60">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-5 py-8 text-sm text-muted-foreground sm:flex-row">
          <p>
            © {new Date().getFullYear()} Market Mind. Made for F-commerce in
            Bangladesh.
          </p>
          <div className="flex gap-5">
            <Link href="/login" className="hover:text-foreground">
              Log in
            </Link>
          </div>
        </div>
      </footer>
    </div>
  )
}

function SectionHeading({
  kicker,
  title,
  body,
}: {
  kicker: string
  title: string
  body: string
}) {
  return (
    <div className="mx-auto max-w-2xl text-center">
      <p className="text-xs font-semibold tracking-widest text-primary uppercase dark:text-emerald-400">
        {kicker}
      </p>
      <h2 className="mt-3 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
        {title}
      </h2>
      <p className="mt-4 text-pretty text-muted-foreground">{body}</p>
    </div>
  )
}

function PriceRow({
  label,
  value,
  muted,
  lock,
}: {
  label: string
  value: string
  muted?: boolean
  lock?: boolean
}) {
  return (
    <div className="flex items-center justify-between border-b border-white/10 py-3 text-sm">
      <span className="text-white/60">{label}</span>
      {lock ? (
        <span className="flex items-center gap-1.5 text-white/50">
          <ShieldCheckIcon className="size-4" />
          {value}
        </span>
      ) : (
        <span
          className={muted ? "text-white/60 line-through" : "font-semibold"}
        >
          {value}
        </span>
      )}
    </div>
  )
}

function Bubble({
  from,
  children,
}: {
  from: "customer" | "shop"
  children: React.ReactNode
}) {
  return (
    <div
      className={
        from === "customer"
          ? "ml-auto max-w-[80%] rounded-2xl rounded-br-sm bg-primary px-3.5 py-2 text-sm text-primary-foreground"
          : "max-w-[85%] rounded-2xl rounded-bl-sm bg-muted px-3.5 py-2 text-sm"
      }
    >
      {children}
    </div>
  )
}

function ChatMockup() {
  return (
    <div className="relative animate-in delay-150 duration-700 fill-mode-both fade-in slide-in-from-bottom-6">
      <div className="mx-auto w-full max-w-sm border border-border bg-background shadow-2xl shadow-primary/10">
        <div className="flex items-center gap-3 border-b border-border px-4 py-3">
          <span className="grid size-9 place-items-center rounded-full bg-primary/15 text-sm font-semibold text-primary">
            DH
          </span>
          <div>
            <p className="text-sm font-semibold">Deshi Hat Fashion</p>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <span className="size-1.5 rounded-full bg-primary" />
              Replies instantly
            </p>
          </div>
        </div>
        <div className="space-y-2.5 p-4">
          <Bubble from="customer">Eid panjabi ache? dam koto?</Bubble>
          <Bubble from="shop">
            Eid Premium Panjabi: ৳2,450
            <br />
            Cotton silk, size M theke XXL porjonto ache.
          </Bubble>
          <div className="grid max-w-[85%] grid-cols-3 gap-1">
            {[
              "from-emerald-200 to-emerald-400",
              "from-amber-100 to-amber-300",
              "from-sky-100 to-sky-300",
            ].map((g) => (
              <div
                key={g}
                className={`aspect-square rounded-md bg-gradient-to-br ${g} dark:opacity-70`}
              />
            ))}
          </div>
          <Bubble from="customer">1800 e deben? 2 ta nibo</Bubble>
          <Bubble from="shop">
            2 ta nile proti piece ৳2,250 e dite pari. Order korte chaile address
            r phone number den.
          </Bubble>
        </div>
      </div>

      <div className="absolute top-10 -left-2 hidden animate-in border border-border bg-background px-3 py-2 shadow-lg delay-500 duration-700 fill-mode-both fade-in slide-in-from-left-4 sm:block lg:-left-10">
        <p className="flex items-center gap-2 text-xs font-medium">
          <ShieldCheckIcon className="size-4 text-primary" />
          Floor price protected
        </p>
      </div>
      <div className="absolute -right-2 bottom-8 hidden animate-in border border-border bg-background px-3 py-2 shadow-lg delay-700 duration-700 fill-mode-both fade-in slide-in-from-right-4 sm:block lg:-right-6">
        <p className="flex items-center gap-2 text-xs font-medium">
          <TruckIcon className="size-4 text-primary" />
          Order #1042 booked
        </p>
        <p className="mt-0.5 text-[11px] text-muted-foreground">
          Tracking id sent to customer
        </p>
      </div>
    </div>
  )
}

function OwnerMockup() {
  const stats = [
    ["Orders today", "18"],
    ["Sales today", "৳32,400"],
    ["Chats answered", "146"],
  ]
  return (
    <div className="border border-border bg-background shadow-xl">
      <div className="flex items-center gap-1.5 border-b border-border px-4 py-2.5">
        {[0, 1, 2].map((i) => (
          <span key={i} className="size-2.5 rounded-full bg-border" />
        ))}
        <span className="ml-3 text-xs text-muted-foreground">Overview</span>
      </div>
      <div className="p-5">
        <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">
          Needs you
        </p>
        <div className="mt-3 space-y-2">
          <div className="flex items-center justify-between border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-sm">
            <span>7 orders to book with courier</span>
            <ArrowRightIcon className="size-4" />
          </div>
          <div className="flex items-center justify-between border border-border px-3 py-2 text-sm">
            <span>3 products low on stock</span>
            <ArrowRightIcon className="size-4" />
          </div>
        </div>
        <div className="mt-5 grid grid-cols-3 gap-px border border-border bg-border">
          {stats.map(([label, value]) => (
            <div key={label} className="bg-background p-3">
              <p className="text-[11px] text-muted-foreground">{label}</p>
              <p className="mt-1 font-semibold tabular-nums">{value}</p>
            </div>
          ))}
        </div>
        <div className="mt-5 border border-dashed border-primary/40 bg-primary/5 p-3 text-sm">
          <p className="text-xs text-muted-foreground">Asked from Claude</p>
          <p className="mt-1">
            “What&apos;s low on stock and what sold today?”
          </p>
        </div>
      </div>
    </div>
  )
}
