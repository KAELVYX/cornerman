// What to say back. A fixed playbook, not text made up on the spot, so a seller
// can read and change every line before a call.
// "hear" holds the kind of thing each line answers. The model compares what the
// prospect said with these, and the closest one wins.
//
// The seller is Pinwheel, a made-up company that gets invoices paid on time.

export const PLAYBOOK = {
  not_interested: { name: "Not interested", tip: "It's a reflex. Ask for less, not more.", lines: [
    { say: "Fair enough, most people say that before they know why I called. Can I have twenty seconds?", hear: ["I'm not interested", "no thanks", "not interested, sorry"] },
    { say: "No problem. Just so I know, do your invoices already get paid on time?", hear: ["we don't need that", "we don't have that problem", "we manage fine without it"] },
    { say: "That's fine, I won't push. May I check back in the spring?", hear: ["it's a hard no", "nothing you say will change my mind", "I'm going to stop you there"] }] },
  send_email: { name: "Send me an email", tip: "Often a polite goodbye. One question tells you which.", lines: [
    { say: "Happy to. So I send the right page: is it the chasing that hurts, or the cash flow?", hear: ["just send me an email", "send me some information", "do you have a brochure"] },
    { say: "Will do. When should I ring to hear what you think, Tuesday or Wednesday?", hear: ["send it over and I'll take a look tonight", "I'll read it when I get a chance", "send it and I'll get back to you"] },
    { say: "Of course. What's the best address? I'll keep it to one page.", hear: ["let me give you my email address", "send it to our office email", "email the owner"] }] },
  too_expensive: { name: "Too expensive", tip: "Don't drop the price. Weigh it against the problem.", lines: [
    { say: "I hear you. If one late invoice a month came in on time, would it pay for itself?", hear: ["that's too expensive", "that's a lot of money", "the price is too high"] },
    { say: "That's fair. If the price were right, is this something you'd want?", hear: ["it's not in our budget", "we have no money for that this year", "we can't afford it"] },
    { say: "I can't cut the price, but I can start you with one month. Would that help?", hear: ["can you do any better on the price", "is there a discount", "your competitor is cheaper"] }] },
  have_provider: { name: "Already has someone", tip: "Good news: they already pay for this. Find the gap.", lines: [
    { say: "Good, so it already matters to you. How many hours a week does the chasing take?", hear: ["my bookkeeper does all of that", "we have someone in the office for that", "my wife does the books"] },
    { say: "Good to hear. If you could change one thing about how they do it, what would it be?", hear: ["we already use a company for this", "we're with another provider", "we're under contract with someone"] },
    { say: "Makes sense. Does it stop by itself the moment somebody pays?", hear: ["our software already does that", "we have a system in place", "we use a tool that sends reminders"] }] },
  bad_timing: { name: "Bad timing", tip: "Offer two real times. \"Later\" means never.", lines: [
    { say: "Sounds like I caught you mid-rush. Tomorrow at ten, or Thursday at three?", hear: ["I'm in the middle of something", "now's not a good time", "can you call me back"] },
    { say: "Then I'll be quick. Ten seconds, and you tell me if it's worth a second call?", hear: ["I only have a minute", "I have thirty seconds", "I'm busy, what is it"] },
    { say: "No problem. When does it calm down? I'll put that week in my diary now.", hear: ["we're swamped this month", "it's our busiest season", "call me next quarter"] }] },
  need_to_check: { name: "Needs to ask someone", tip: "Get the other person on the next call.", lines: [
    { say: "Makes sense. Let's do fifteen minutes with both of you, so you don't have to explain it twice.", hear: ["I have to run it by my partner", "I need to ask my wife", "we decide these things together"] },
    { say: "Of course. What will they ask first? I'll get you the answer now.", hear: ["I need to ask my boss", "it has to be approved by the board", "our director signs off on that"] },
    { say: "Take your time. What's the one thing you'd want to be sure of first?", hear: ["I need to think about it", "let me sleep on it", "I want to look at the numbers first"] }] },
  who_is_this: { name: "Who is this?", tip: "Be straight. Dodging is what sounds like a scam.", lines: [
    { say: "Fair question. Yes, it's a sales call. Give me twenty seconds, and then you can hang up on me.", hear: ["is this a sales call", "are you selling something", "sorry, who is this"] },
    { say: "I'm Dana, from Pinwheel. We help shops get their invoices paid on time.", hear: ["what company is this", "where are you calling from", "I've never heard of you"] },
    { say: "Good that you ask. It's Dana, from Pinwheel, and you can ring me back on our main line.", hear: ["is this a scam", "how did you get my number", "are you a robot"] }] },
  wrong_person: { name: "Wrong person", tip: "Whoever picks up can open the door. Thank them.", lines: [
    { say: "Thanks for telling me. Who looks after invoices, and when are they usually in?", hear: ["I don't handle that", "that's not my department", "the owner isn't here"] },
    { say: "My mistake, sorry about that. I'll take this number off.", hear: ["you have the wrong number", "nobody here by that name", "this is a private house"] },
    { say: "That helps, thank you. Could you put me through, or should I ring back?", hear: ["I'm just the receptionist", "I can transfer you", "can I take a message"] }] },
  stop_calling: { name: "Stop calling", tip: "Don't pitch. Take them off the list and end the call.", stop: true, lines: [
    { say: "Understood. I'm taking you off our list now, and we won't call again. Sorry to bother you.", hear: ["stop calling me"] }] },
  burned_before: { name: "Burned before", tip: "Ask what broke. That's the thing to fix.", lines: [
    { say: "Ouch. What broke first, the setup, or what it sent to your customers?", hear: ["we tried a tool for this and it was a disaster", "we used something similar and it didn't work", "the last one was a nightmare"] },
    { say: "I'm sorry to hear that. What would have made it worth keeping?", hear: ["it was a waste of money", "we paid for it and never used it", "nobody used it"] },
    { say: "Then don't trust me yet. What would you need to see before you'd try again?", hear: ["I've heard that promise before", "I don't trust these things anymore", "I got ripped off by a company like yours"] }] },
  asks_price: { name: "Asks the price", tip: "Say the number, then ask what the problem costs.", lines: [
    { say: "Ninety a month. What {does|do} {an hour|HOURS hours} a week of chasing cost you now?", hear: ["how much is it", "what does it cost", "just tell me the price"] },
    { say: "Ninety a month, everything included. There's no setup fee.", hear: ["is there a setup fee", "are there extra charges", "what's included in the price"] },
    { say: "Most shops pay ninety a month. How many invoices do you send in one?", hear: ["what would a company my size pay", "can you give me a ballpark", "do you charge per user"] }] },
  asks_proof: { name: "Wants proof", tip: "Show it, don't argue it. This is interest.", lines: [
    { say: "Let me show you instead of telling you. Can you spare fifteen minutes this week?", hear: ["does it actually work", "can I see it in action", "do you have a demo"] },
    { say: "It checks your bank, sees who hasn't paid, and sends a polite nudge. When they pay, it stops.", hear: ["how does it work", "what does it actually do", "walk me through it"] },
    { say: "I can put you on the phone with someone who uses it. Would that help?", hear: ["who else is using it", "do you have references", "have you got any case studies"] }] },
  contract: { name: "Afraid of a contract", tip: "Answer it first, then go back to the problem.", lines: [
    { say: "No contract. It's month to month, and you can stop any time.", hear: ["is there a contract", "how long am I tied in for", "I don't want to be locked in"] },
    { say: "You can leave with one click and keep all your data. Does that settle it?", hear: ["what if I want to cancel", "how do I get out of it", "are there cancellation fees"] },
    { say: "You won't sign a thing today. Let's see if it even fits first.", hear: ["I'm not signing anything today", "I don't do contracts"] }] },
  ready: { name: "Ready to go", tip: "Stop selling. Book it.", lines: [
    { say: "{WHEN} it is. The invite is on its way.", needs: "when", hear: ["Thursday at two works for us", "I'm free on Monday"] },
    { say: "Great. Tuesday at ten, or Wednesday at two?", hear: ["that sounds good, what's next", "let's do it", "okay, book me in"] },
    { say: "I'll send it while we're talking. What's the best email?", hear: ["send me the invite", "how do I sign up"] }] },
  chat: { name: "Just talking", tip: "Nothing to answer. Let them talk.", lines: [] },
};
