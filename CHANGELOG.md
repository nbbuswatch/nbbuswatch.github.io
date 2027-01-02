# Changelog

Notable changes to Northern Beaches Bus Watch (https://nbbuswatch.github.io).
Routine data updates aren't listed. Each release has a version number and its Sydney date.
Launch on 26 Nov 2026 was v1.0, and each release since adds one to the second number
(v1.1, v1.2 and so on). The current version shows at the bottom of the Home page.

Changes marked **Counting change** alter how a figure is worked out, so numbers before and
after that date may not be directly comparable. Those are also noted on the site under
"How this is measured".

## v1.116 (3 Jan 2027): Little bus: waking hours only

- Owner asked for waking hours only: the random on-blocks (15 to 60 minutes, same for everyone that day) now all fall between 6am and 10pm Sydney time, adding up to 25% of those hours (4 hours a day). Nothing overnight.
- Settings has two new sliders for the start and end hour.

## v1.115 (3 Jan 2027): Our vision: new wording

- Owner approved new wording for the vision page: it now says we capture and display the live data so anyone can gauge performance independently, and ends "Just the facts, fair to everyone."

## v1.114 (3 Jan 2027): Bus Farts game taken off the site

- Owner asked for it to be off the website altogether: /bus-farts/ is gone. The video tools stay in tools/manual in case it's ever wanted again (it's also in git history).

## v1.113 (3 Jan 2027): Our vision link off the Install and Bus Farts pages

- Owner didn't want it there: the "Our vision" link now only shows on the home page, route pages, route list and How we count.

## v1.112 (3 Jan 2027): Our vision page

- New small page /vision/ with the Bus Watch vision, agreed by the owner: "Buses on the Northern Beaches and North Shore that run when they say they will, on timetables that give drivers a fair go. We get there with honest figures that passengers and decision makers can both trust. Facts, never a bash page."
- A small "Our vision" link at the bottom of the home page, every route page, the route list, How we count, Install and Bus Farts. Display only.

## v1.111 (3 Jan 2027): Little bus: only on for about a quarter of the day

- Owner asked for it to run less: it now only starts drives inside random on-blocks of 15 to 60 minutes that add up to 25% of each day (6 hours), Sydney time. Outside those blocks it stays off.
- The blocks are worked out from the date, so everyone gets the same on-times that day and they change every day. A drive already going when a block ends finishes normally.
- Previews (?preview=bus) and the settings page's Play button ignore the blocks. Settings has sliders for the share of the day and the block lengths.

## v1.110 (2 Jan 2027): Little bus: no more freezing with siren vehicles, always comes back

- The bus no longer stops for the whole time a police car, ambulance or fire truck drives around. It only pulls over for a few seconds when one comes close, then carries on.
- No stand-offs: if a siren vehicle holds the bus up for more than about 4 seconds, or hangs about for more than about 24 seconds, it turns off (fades away) and the bus keeps going.
- The next drive always comes: switching apps mid-drive used to stop it for good, and a drive cut short now brings the next one sooner. A safety check every few seconds restarts it if a drive ever stops drawing or the next one doesn't turn up.
- Tested: 110+ drives with a siren vehicle on nearly every one, at phone frame rates with app switches: no errors, nothing vanishing on screen, longest hold-up by a siren vehicle under 5 seconds, next drive always within 45 seconds.

## v1.109 (2 Jan 2027): Little bus: on every page except the Report tab

- Added to the last two pages that didn't have it (the Bus Farts game page and the owner page).
- On any page or tab with too few boxes on screen to make roads from, it now drives a grid of streets over the screen instead of not turning up at all.
- Owner asked for it to stay off the Report tab: it doesn't start there, and leaves if you switch to Report mid-drive. The countdown carries on and it comes back on the next tab.

## v1.108 (2 Jan 2027): Little bus: smoother on phones, never freezes

- Much less redrawing each frame: lights, indicators and the bendy bellows only redraw when they change (about 9 drawing updates a frame down to about 1).
- The screen size is read once per resize, not every frame, and the page is measured at most once every few seconds when the emergency vehicle looks for another street, so phones don't redo the page layout while the bus moves.
- If anything ever goes wrong mid-drive, the bus is cleared and comes back next time instead of freezing on the page. If the bus hasn't moved for 14 seconds, that drive fades out and a fresh one comes later.
- Turning the phone round no longer stops the bus for good.
- The emergency vehicle looks further ahead before moving off near people, so it stops and starts less.

## v1.107 (2 Jan 2027): Little bus: gives way to sirens, emergency vehicles never vanish on screen

- When a police car, ambulance or fire truck is driving about, the bus pulls over to the kerb, indicates and waits until it has gone by and is well away.
- The emergency vehicle picks roads that keep clear of the parked bus. If the bus ends up in its way, it changes course early, backs up a little, or turns round on the spot and takes another street. It no longer disappears in view.
- People waiting at a stop step back off the road to let it past. Kids and the lollipop lady carry on past a stopped vehicle but wait for a moving one.
- The bus never drives into the emergency vehicle.

## v1.106 (2 Jan 2027): Little bus: on every tab and page (trial)

- The little bus, its passengers and the emergency vehicles now run on every tab and on the route pages and How we count page, following the page as you scroll. On tabs and pages without tiles it drives round whatever blocks are on screen.
- Switching tabs no longer ends a drive: the bus finds its way round the new tab's layout. The countdown to the next drive carries on across tabs and pages instead of starting again.
- The animation code now lives in assets/zipbus.js, shared by all pages (route pages and How we count get it from the page builder).

## v1.105 (2 Jan 2027): Little bus: people and extras 50% bigger (trial)

- Passengers, the lollipop lady, crossing kids, the brush turkey, the surfboard, cyclist, wheelchair, pram and ramp are all 50% bigger. Vehicles stay the same size.
- Waiting people stand a little further back on the footpath in a short queue two abreast, and stops are kept well clear of corners so a queue never reaches back into a side street.
- Kids, the turkey or a cyclist no longer vanish when the route is extended for a coming emergency vehicle.

## v1.104 (2 Jan 2027): Little bus: emergency vehicles stop for people (trial)

- Emergency vehicles now treat kids on a crossing, the lollipop lady, the brush turkey, cyclists and people waiting at stops as things to stop for. At a crossing they pull up and wait until everyone is across, then go. People and the turkey wait for a vehicle that's already there, and a cyclist pulls off the road for it.
- Tested over 30 minutes of drives with all three vehicles, normal and bendy buses, with crossings, turkeys and cyclists forced on: no vehicle touched a person, the turkey, a cyclist or the bus.

## v1.103 (2 Jan 2027): Little bus: bigger people and smoother on phones (trial)

- Waiting and departing people drawn bigger again (about 15 px on a phone); surfboard and cyclist sized to match.
- Smoother on phones: every moving thing now moves by transform only (no page re-layout each frame), the bus's soft shadow only shows on computers (a blur that phones redraw every frame), and the screen-width read each frame is cached.

## v1.102 (2 Jan 2027): Little bus: still look at the passengers and extras (trial)

- ?preview=bus&gallery shows every passenger type and extra standing still, at phone size and three times bigger, so they can be checked without chasing the bus.

## v1.101 (2 Jan 2027): Little bus: people and extras you can tell apart (trial)

- Waiting and departing passengers are bigger (about 15 px on a phone) and a mix of commuters: men and women, older people with grey hair and a walking stick, young people with headphones, school kids with hats and backpacks, and now and then someone with a guide dog. Skin tones, hair and clothes vary. They shrink as they step on and grow again as they step off.
- The extras are redrawn bigger and clearer: brush turkey with a fanned tail, red head and yellow wattle; lollipop lady in hi-vis with a round STOP sign; kids in school hats; surfer with a bright striped board; cyclist with a bike and yellow helmet; wheelchair or pram with a striped ramp; heavier rain and white wipers.
- Extras sliders saved on a phone before this version are ignored, so everyone gets 1 to 4 extras a drive.

## v1.100 (2 Jan 2027): Little bus: 1 to 4 extras every drive (trial)

- Every drive now gets a random 1 to 4 of the extras. Road scenes come one after another with a short break between, and the drive runs a few seconds longer to fit them in.
- Settings: new "Fewest extras" slider next to "Most extras" (now up to 4).

## v1.99 (2 Jan 2027): Little bus: seven Beaches extras (trial)

- Now and then a drive has one or two little scenes: a surfer boards with a board that pokes out the window; a brush turkey wanders across and the bus waits; a school crossing where the lollipop lady holds up the sign while a line of kids cross; the bus kneels and a ramp slides out for a wheelchair or pram; someone sprints for the bus just as it's pulling out and it waits; a cyclist the bus sits behind and then passes wide; and a light rain shower with the wipers going.
- The smoke puff when pulling away is gone.
- Settings: how often extras show up, the most on one drive, and an on/off switch for each.

## v1.98 (2 Jan 2027): Little bus: smoother emergency vehicles (trial)

- The emergency vehicle now glides into the passing lane and back out on a smooth curve, nosing into the lane change, instead of jumping sideways.
- It looks far enough ahead to stop in time, waits a moment when there's no room rather than flicking between stop and go, and takes corners wider and slower while driving around.
- It only comes past once the whole bus, bendy included, is straight on the road, and the bus always stops fully for it.

## v1.97 (2 Jan 2027): Little bus: emergency vehicles never drive through the bus (trial)

- When it passes or overtakes, the emergency vehicle swings out into a lane clear of the whole bus (bendy included) and its own width, then eases back in.
- If there's no room yet it slows down and pulls out wider first.
- While driving around it gives way to the bus: it waits if the bus is ahead, steps aside if the bus is coming its way, goes around a bus stopped at a stop, and turns off out of sight if it gets boxed in.

## v1.96 (2 Jan 2027): Little bus: more bendy buses (trial)

- About half of all drives are now a bendy bus (was 3 in 10). The settings slider still changes it.

## v1.95 (2 Jan 2027): Little bus: emergency vehicles more often (trial)

- An emergency vehicle now turns up on every first or second drive (about 2 in 3) by default. The settings sliders still change it.

## v1.94 (2 Jan 2027): Little bus: emergency vehicle drives around first (trial)

- The emergency vehicle now drives around the screen on its own for about 10 seconds with its lights going, a bit quicker than the bus and easing off for corners.
- Then it comes along the bus's road, from behind or head-on, at up to about twice the bus's top speed. The bus only pulls over once it gets close.
- While one is on its way the bus keeps driving so they meet, and the last stop waits until it has gone past.

## v1.93 (2 Jan 2027): Little bus: Sydney-style emergency vehicles (trial)

- Police car is white with blue and white checks and a red and blue lightbar. Ambulance is white with a yellow roof, red and yellow checks and a red and blue lightbar. Fire truck is red with a ladder on the roof and red and white lights.
- Bigger lightbars plus flashing corner lights, still about two flashes a second. Colours and checks only, no badges or words.

## v1.92 (2 Jan 2027): Little bus: emergency vehicles from either way, easier to see passengers (trial)

- An emergency vehicle now turns up on one drive in every 2 to 4. Half the time it comes up from behind, half the time it comes towards the bus. The bus indicates, pulls over to the kerb and stops or slows right down, and the vehicle swings out around it and races off.
- Passengers on board are bigger, brightly coloured heads with a white outline, so you can see the seats fill and empty.
- Settings: emergency vehicle frequency is now "at least every" and "at most every" so many drives (0 turns it off).

## v1.91 (2 Jan 2027): Little bus: no more circling, emergency vehicles (trial)

- Each drive now crosses the screen one way (top to bottom or the reverse on a phone), weaving from side to side. It never doubles back and never passes the same corner twice.
- On about 4 in 10 drives a police car, ambulance or fire truck comes up behind with its lights flashing. The bus indicates, pulls over to the kerb and stops, the emergency vehicle races past at nearly three times the bus's speed, then the bus indicates and pulls out again. Lights flash twice a second.
- New setting for how often emergency vehicles show up. Add &ev=1 to a preview link to see one every time.

## v1.90 (2 Jan 2027): Little bus: headlights and brighter lights (trial)

- Headlights with a soft beam ahead of the bus. Indicators, brake lights and tail lights are all brighter, with a glow.

## v1.89 (2 Jan 2027): Little bus: more realistic body and bendy joint (trial)

- The bus now looks more like a real bus from above: rounded front, window band along each side with passengers' heads, a shaded roof with air conditioning unit and hatches, engine grille and a soft shadow.
- The bendy bus's back half is towed like a real one: it turns on the joint and its wheels follow behind, so it cuts the corner and swings in. The bellows stretch on the outside of a bend and squash on the inside, with the turntable ring showing.

## v1.88 (2 Jan 2027): Little bus: brighter indicators and brake lights (trial)

- Indicators flash bright amber about 2 seconds before each turn, on the left when pulling in to a stop and on the right when pulling out.
- Brake lights glow red whenever the bus slows or stops. Both halves of a bendy bus have them.

## v1.87 (2 Jan 2027): Little bus: last stop, both doors and bendy buses (trial)

- Near the end of each drive the bus makes a last stop where everyone gets off quickly, then the empty bus drives off the screen.
- People getting off use the front and back doors (and the third door on a bendy bus), all on the kerb side.
- About 3 in 10 drives are a bendy bus that bends round corners. Bendy drives last 30 to 45 seconds, have an extra stop or two and bigger groups waiting.
- New settings: share of bendy buses, bendy drive length and most people at a bendy stop. Add &bendy=1 to a preview link to see one every time.

## v1.86 (2 Jan 2027): Little bus: flowing route, people turn up just ahead (trial)

- Each drive now has a general direction, like top left to bottom right, and wanders off it at random before sweeping back the other way.
- Passengers now turn up at the kerb 1 to 3 seconds before the bus gets there, standing about, then line up neatly at the front door as it pulls in.
- No figures change.

## v1.85 (2 Jan 2027): Little bus: people get on at the kerb side (trial)

- Passengers now always wait and get on at the bus's front door on its left side, like a real Aussie bus, and get off at the back door on the same side.
- Stops are only placed where that side is on screen, so you can still see everyone.
- No figures change.

## v1.84 (2 Jan 2027): Little bus follows you down the page (trial)

- When you scroll, the little bus now drives after you through the gaps. If it falls behind it speeds up to catch up, then slows back to its normal pace once it's on screen again.
- No figures change.

## v1.83 (2 Jan 2027): Little bus timing (trial)

- The little bus now first turns up within 30 seconds of opening the page, drives for about 20 to 30 seconds, then comes back after a 20 to 40 second break.
- No figures change.

## v1.82 (2 Jan 2027): Little bus comes round more often (trial)

- The little bus now turns up every 15 to 30 seconds instead of every 30 seconds to 2 minutes.
- No figures change.

## v1.81 (2 Jan 2027): Little bus: seen from above, filling up with passengers (trial)

- The little bus is now drawn from above, with indicators that flash before it turns a corner and brake lights when it slows or stops.
- You can see passengers in its seats. At each stop a few people walk up and get on and now and then someone gets off, so it fills up as it goes.
- Stops stay well in from the edges of the screen, with people waiting on the side facing the middle, so you can always see them.
- No figures change.

## v1.80 (2 Jan 2027): Little bus: wanders the whole screen (trial)

- The little bus now picks a new random way at every corner, drives through the gaps all over the screen and never turns back on itself.
- Its bus stops are spread out along the way instead of bunched together.
- No figures change.

## v1.79 (2 Jan 2027): Little bus: bigger, easier to see and zippier (trial)

- The little bus is now about 2 cm long on a phone, more solid, with a soft outline so it stands out.
- It's zippy again as it drives round the tiles, still stopping to pick people up.
- No figures change.

## v1.78 (2 Jan 2027): Little bus: slower, drives round the tiles and picks people up (trial)

- The little bus now drives around the page for about 20 to 30 seconds, following the edges of the tiles and cards, at about half its old speed.
- It stops at small red flashing bus stops along the way and picks people up.
- It's see-through, so the words underneath still show.
- Still a trial: taps go straight through it, and it stays off if your phone is set to reduce motion.
- No figures change.

## v1.77 (2 Jan 2027): A little bus now and then (trial)

- Every 30 seconds to 2 minutes a tiny Bus Watch bus zips across the screen, speeding up and slowing down, and now and then it turns a corner. It's a trial.
- Taps go straight through it, so it never gets in the way, and it stays off if your phone is set to reduce motion.
- No figures change.

## v1.76 (1 Jan 2027): "Perfect so far" on the dial

- When today has no cancelled trips and every checked bus left on time, with at least 200 trips due, the Home dial gets a soft green glow and a small "Perfect so far" badge. It fades away as soon as either figure slips. Works on the Keolis and CDC switches.
- Fixed wording: "none trips cancelled" now reads "no trips cancelled".
- No figures change.

## v1.75 (1 Jan 2027): Grey dial while waiting for today's first 50 trips

- Until 50 trips have been due today (and overnight), the Home dial and its needle now show in grey with "Waiting for 50 trips" (or "Not started yet"), plus how many trips are due so far today.
- Yesterday's rating is still shown, but small and named, like "Fair yesterday · 6 of 555 trips cancelled", so it isn't mistaken for today's.
- Works the same on the Keolis and CDC switches. No figures change.

## v1.74 (31 Dec 2026): Timetable link on route pages

- Each route page now has a "Today's timetable" link. It opens the full list of today's buses for that route, and tapping a trip shows its stop times, with live times for late buses.
- No figures change.

## v1.73 (31 Dec 2026): Stop times on My bus, your saved buses and Alerts

- Your saved buses on the Next bus tab and the buses on your Alerts list now have a "Stop times" link that opens that bus's times at the main stops, with your stop marked.
- On the page listing all of today's buses for a route, opening a trip now shows its stop times too.
- Late buses show live times, the same as on Near me. No figures change.

## v1.72 (31 Dec 2026): School tab: more for parents

- Pick a school and you now see every school bus that stops there, morning and afternoon, before you enter your home. Tap Show route to see it on the map.
- Save your school and home on your phone, so your buses show straight away next time. It's kept on your phone only and you can remove it.
- Share a link to any school's buses, handy for school group chats and newsletters.
- New folding sections: 2027 school term dates with a countdown, who can get free school travel (with a rough distance from your home), and bus safety tips for kids.
- The school holidays note now counts down the days until school goes back.

## v1.71 (31 Dec 2026): Stop times on the School tab

- On the School tab, tap any school bus in your results to see its stop times from the school timetable, with your stop and the school marked. "Show all stops" lists every stop.
- No figures change.

## v1.70 (31 Dec 2026): Diversions no longer count as planned cancellations

- **Counting change (from 31 Dec 2026).** Tonight's New Year's Eve alerts from Transport for NSW (Manly Wharf, Dee Why, North Sydney, Wynyard, Cremorne Point) are all diversions: buses still run, on a different route. Before this change, any cancellation on those routes during those hours would have been left out of the figures as "planned", even one caused by a driver or bus shortage. Now a whole route's cancellations are only left out when the alert says the service won't run or is reduced. Trips an alert names one by one are still left out. No trip had been left out since the feature started on 22 Dec, so no earlier figures change.

## v1.69 (31 Dec 2026): Live times in the stop list

- When you open a bus's stop times on Near me or Next bus and that bus is running late, the stops still to come now show when it should really get there, with the timetable time in small grey underneath. Buses with no live position, or running on time, still show the timetable times.
- No figures change.

## v1.68 (30 Dec 2026): Stop times on the Next bus tab too

- When you pick a route on the Next bus tab, you can now tap any of the next buses to see its timetable times at the main stops, the same as on Near me. "Show all stops" lists every stop. Tap again to close it.
- Timetable times only. No figures change.

## v1.67 (30 Dec 2026): Tap a bus on Near me to see its stop times

- On the Near me tab, tap any bus in the list to open its stop times. It shows the timetable times at the main stops on that trip, from the first stop to the last, with your stop marked in red. Tap again to close it.
- "Show all stops" lists every stop on the trip. Stops the bus has already passed are faded.
- These are timetable times only. No figures change.

## v1.66 (30 Dec 2026): Daily stats off the Facebook Page too

- The Facebook Page now matches Instagram: no 6:45am morning story, no daily numbers Reels or bad-day posts, and no Saturday stats post.
- The Monday weekly roundup still goes to the Page and Instagram. The Thursday handy-tip Reel comes back on both from Thursday 4 March 2027.
- One exception: on a day the network rating reaches Extremely bad (10% or more trips cancelled, under 75% on time, or a peak that bad), that day's numbers Reel goes to the Page and Instagram at 5:30pm (Sunday 6pm). At most one in any 7 days.
- Feature videos are posted by hand as before. Group posts in the 9am email (Mon/Wed/Fri) are unchanged. No figures change.

## v1.65 (29 Dec 2026): Version numbers

- Every release now has a version number, starting from v1.0 at launch on 26 Nov 2026. Earlier releases in this list have been numbered in order.
- The current version shows in small print at the bottom of the Home page and links to this list.
- No figures change.

## v1.64 (29 Dec 2026): Home dial follows the Keolis / CDC switch

- The "right now" dial at the top of Home now follows the switch below it. Pick CDC and the dial, its rating, the last-hour line and the Live time show CDC's figures; pick Keolis and it goes back.
- The CDC dial is labelled "CDC Beaches routes" and notes it covers 16 routes, not all of Region 14.
- Same rating bands and minimums for both. CDC runs fewer trips, so outside busy times it often rates on today so far rather than the last hour, and it says so.
- CDC's last hour is now saved with its other figures, worked out the same way as Keolis. No existing figure changes.
- **Counting change (Saturday post only):** from Sat 9 Jan 2027 the Saturday "Keolis vs CDC" post compares Keolis with CDC's 16 routes through the Northern Beaches, the same routes the site counts, instead of all of CDC's Region 14. Earlier posts used the whole region. Site figures don't change.

## v1.63 (29 Dec 2026): Daily stats off Instagram

- The 6:45am story, the daily Reels (Tuesday and Sunday numbers, Thursday handy tip, bad-day posts) and the Saturday 10am post now go to the Facebook Page only.
- Instagram gets just the Monday weekly roundup, plus feature videos posted by hand. The Thursday handy-tip Reel is only paused there: it goes back on Instagram by itself from Thursday 4 March 2027, after the feature Reel series ends.
- Group posts in the daily email are unchanged. No figures change.
- Switches in tools/post_social.py: IG_DAILY_STATS (story and daily Reels), IG_SATURDAY (Saturday post) and IG_TIP_FROM (date the Thursday tip returns to Instagram). True puts them back on Instagram.

## v1.62 (28 Dec 2026): Month by month, pick your own dates, full route history

- **Month by month:** a new table under More stats shows each calendar month: trips, cancellations (about 1 in N), on-time % and the worst route. Finished days only; the current month says "so far".
- **Pick your own dates:** choose any from and to dates (school holidays, a strike week) for total cancellations, on-time %, the worst and best day, and the worst routes in those dates.
- **Day by day chart:** new "All time" option alongside 7 days, 30 days, 90 days and 1 year.
- **Full route history:** route lookups, route reports and route pages now cover every day since tracking began (they stopped at 90 days before). Each route page also gets a month-by-month table.
- No figures change; these are new ways to look at the same numbers.

## v1.61 (27 Dec 2026): Shorter, simpler daily Reels, 3 a week
- The daily Reel is now about 10 seconds: three plain slides with big text, the headline readable from the first frame.
- It goes out on Tuesday, Thursday and Sunday instead of every day. Tuesday and Sunday show the day's numbers in one of three looks (longest wait, trips cancelled, worst route); Thursday is a handy tip on using the site (alerts, Next bus, route pages). Other days only post when the day rates Bad or worse, or sets a record.
- Two-week test from 29 Dec to 10 Jan: some Reel days post at 8am (yesterday's whole day) and some at 5:30pm (Sun 6pm), to see which time does better. tools/time_test.py compares them from a Business Suite export.
- Captions: easier one-word questions, a free-alerts line in place of "follow for tomorrow's numbers", and 3 to 5 local hashtags kept on every post.
- Posts now ask outright for a share ("Know someone who catches the 144? Send them this.").
- The Monday week in review goes up as a plain image post on Facebook and Instagram instead of a Reel. It stays in the Monday group posts. Saturday posts are unchanged.
- The daily Reel can have a calm Australian voice-over (ElevenLabs) in place of the music once the ELEVENLABS_API_KEY secret is added; posts with the voice carry an ElevenLabs credit. Without the key, the soft music stays.
- Display and wording only; no figures are worked out differently.

## v1.60 (26 Dec 2026): Route previews, common questions and a how-we-count page

- When a route page is shared on Facebook, Messenger and similar apps, the preview now shows that route's own figures (last 7 days, since tracking began, and on time over 30 days), for whole finished days only. The picture is remade once a day after 4am.
- Each route page now ends with a few common questions ("Is the 144 bus cancelled today?", "How often is it cancelled?", "Is it usually on time?"), answered from the same figures shown on the page, so search engines can show them too.
- New page: nbbuswatch.github.io/how-we-count/, with the full "How this is measured" notes on a page of its own. It's built from the same notes on the Home page, so the two always match. Route pages now link to it.
- No change to how anything is counted.

## v1.59 (26 Dec 2026): Route report card and complaints guide

- New on Home: a weekly route report card. Every route gets a grade from A to F for each finished week (Monday to Sunday), using the same bands as the rating dial, and shows whether it did better or worse than the week before. Weeks with a public holiday, and the week school holidays start or end, aren't compared. No change to how anything is counted.
- New on the Report tab: a tucked-away guide to who runs the buses (Keolis Downer Northern Beaches), who owns the contract (Transport for NSW) and where complaints go.
- Report form: the "Email Keolis" step is gone. Keolis's own website sends all feedback and compliments to the Transport for NSW form, so that's now the one place messages go, with an optional email copy to your local MP for complaints.

## v1.58 (25 Dec 2026): New morning story at 6:45am

- The morning Facebook and Instagram story now goes up at 6:45am instead of 7am, so it reaches people before they leave home.
- It now leads with the trips already cancelled for the rest of the morning (until midday), grouped by route: the worst routes with how many trips each, then the other routes by number. It never shows a trip time.
- Under that: how many trips ran in the last hour and how many of them were on time, then how many are already cancelled after midday.
- Yesterday's total is a small line at the bottom. If nothing is cancelled ahead, the story says so in green as good news.
- The longest wait and the "so far today" count are off the morning story; both are still on the site and the 5:30pm Reel. Display only. No figures change.

## v1.57 (25 Dec 2026): Group posts on Mon, Wed and Fri

- The Facebook group posts in the 9am email now come on Mondays, Wednesdays and Fridays only, instead of every day. Monday is still last week's roundup (Mon to Sun). Wednesday covers Monday and Tuesday, and Friday covers Wednesday and Thursday, as one combined set of figures.
- Group posts only ever count whole days that have finished, never part of today, and say which days they cover (for example "Wed and Thu: 61 of 2,689 trips cancelled").
- The follow line now names the next set (Wednesday's, Friday's or Monday's numbers). The weather line shows the worst day of the two.
- On other days the email says there are no group posts today and when the next set comes, and the posts check no longer flags them as missing.
- The rest of the 9am email stays daily. Display and email only. No figures change.

## v1.56 (25 Dec 2026): Fixes to the new boxes

- "Worst route this week" now uses the same 7 days for every route. Before, routes that don't run every day (like the X expresses) were judged on their last 7 days of running, which could stretch back more than a week. Its label now says "Highest share cancelled", since it ranks by share, not by number.
- Worst routes: the last 7 days panel shows the last 7 calendar days, and only the days that route ran.
- The "On time today" panel now says plainly that it counts trips that got 6+ minutes behind anywhere along the route, which is a bigger share than those that left the first stop late.
- On public holidays (like Christmas Day) the boxes no longer say how today compares with usual, since fewer buses run and roads are quieter.
- "How we count" adds how trips with no GPS seen are handled, and the public holiday note.
- Saturday posts: a week with a public holiday now says so under the title (for example "includes Christmas Day").
- Display only. No figures change.

## v1.55 (25 Dec 2026): Tap for details

- Tap any headline box on Home to open a panel with what's behind the figure: which routes and hours for today's cancellations, the routes running latest (grouped by route and time of day), the last 7 days as a small chart, and the longest wait on each route. The CDC boxes work the same way where the data exists.
- Three new boxes: cancellations in today's peak hours (6–9am and 4–7pm), the worst route over the last 7 days, and this month against last month.
- Tap "What the ratings mean" under the live rating to see what Good to Extremely bad stand for.
- A banner on Home shows today's Transport for NSW service alerts for these routes. Tap it to see which routes are affected.
- Worst routes: tap a route to see its last 7 days right there.
- A "How we count" section at the bottom of Home explains the figures in plain words.
- Display only. No figures change.
## v1.54 (25 Dec 2026): Saturday post rotation

- The Saturday 10am Reel on Facebook and Instagram now rotates instead of always being the time-lapse. From Sat 26 Dec: Suburb showdown (Manly, Mosman, Dee Why, Narrabeen to Pittwater and North Sydney ranked by share of trips cancelled), then Route of the week (the route with the highest share cancelled, at least 100 trips, with cancellations by the hour each trip was due), then Keolis vs CDC (Keolis Region 8 beside CDC Region 14 and CDC's routes through the Beaches, same counting). Each covers the 7 days to Friday, compared with the 7 days before.
- From January the 24h time-lapse goes out on the last Saturday of each month, and the rotation carries on the Saturday after.
- Each post is a ticket card that builds up row by row as a 14-second Reel with one of our own soft tracks, with a receipt ref like the other posts.
- Post copies (data/social/copies/log.json) are saved again for automatic posts. Some hand-made card entries had no posting time, which stopped copies saving from 12 Dec.
- Display and posting only. No figures change.

## v1.53 (25 Dec 2026): More colour

- Colours use blue for better and orange for worse, so colour-blind readers can tell them apart. Each colour also comes with a word, an arrow or a number.
- Headline boxes on Home have a coloured strip and a line saying how the figure compares with the last 14 days, for example "Worse than usual".
- The 14-day charts on Home and on each route page show days above the average in orange.
- Worst routes: a shaded bar behind each route's rate, darker for worse.
- Route buttons on Next bus and the routes page show how many of that route's trips were cancelled so far today.
- Cancellations by start hour: the busiest hours for cancellations are in orange.
- Display only. No figures change.

## v1.52 (24 Dec 2026): Easier to find your next bus

- Next bus: the next buses now show straight under the route and direction, so you don't have to scroll on a phone. The questions for saving a bus come after them.
- Route pages have the Alerts tab and a button to get a phone alert when that route is cancelled. It opens Alerts with the route already picked.
- Home: the full list of today's cancelled trips now says how many are so far and how many are cancelled for later, so it matches the "Cancelled today so far" figure.
- Longest waits: says that a red wait means at least twice the usual wait.
- Charts: the "Avg a day" label now sits above the chart, so it doesn't cover a bar.
- Search: clearer page title and description, a short "Questions people ask" section at the bottom of Home, and today's headline figures written into the page about once an hour so search engines can read them.
- Display only. No figures change.

## v1.51 (24 Dec 2026): Christmas look

- Merry Christmas! From 24 to 26 Dec the site has fairy lights, gently falling snow and a Christmas greeting, and the app icon wears a Santa hat. It all goes back to normal on 27 Dec by itself. No figures change.

## v1.50 (21 Dec 2026): Corrected 14, 17 and 20 Dec

- **Correction.** The day totals for 14, 17 and 20 Dec were a little short: 4, 26 and 22 trips were missing from the trip count (mostly late-night BN1 trips), and the on-time figures were worked out on slightly fewer trips. Cancellation counts were right. Overnight on those days, a collector run that had been stuck for hours saved an older copy of the figures over the newer ones just before the day locked. The three days have been put back from the trip-by-trip records, which were complete. Rates change by less than 0.1 of a percentage point. Corrected: 17 Dec 3,456 trips (was 3,430), 20 Dec 2,455 (was 2,433), 14 Dec 3,453 (was 3,449; its on-time figure is now 94.5%, worked out on 3,023 tracked trips instead of 3,139).
- To stop it happening again: each update now starts from the latest saved figures, a stuck step is stopped after a time limit, files are saved in one go so a stopped run can't leave half a file, and each day gets one last whole-day update before it locks.

## v1.49 (21 Dec 2026): Planned cancellations

- **Counting change (from 22 Dec 2026): planned cancellations.** When Transport for NSW takes a trip off for a planned reason (a special event, road closure or roadworks) and says so in its own service alerts, the trip is now treated as taken out of the timetable. It's left out of both the cancelled and the scheduled count, for Keolis and CDC alike. Trips cancelled for operational reasons (staff, buses, breakdowns) are always counted, even during an event, and so is any trip that Transport for NSW's own alerts name as cancelled for an operational reason. Only 22 Dec on uses this; earlier days were not recalculated. The all-Sydney regions table still counts these trips, because other operators can't be checked the same way.
- Live times show these trips in grey as "Planned: road closure" (or similar) instead of red "Cancelled". On days it happens, the headline adds "+N taken off for …, not counted", and the 5:30pm post adds one line saying how many trips were left out and why.
- Every trip left out is listed with its reason and the alert's wording in data/planned.csv, so it can be checked. Today's alerts are in data/alerts.json.
- Phone alerts still warn you when a saved bus is taken off for a planned event, since it still isn't running.

## v1.48 (22 Dec 2026): Tapping an alert opens your bus
- Tapping a cancellation or "back on" alert now opens that bus on My bus, with the cancelled trip and the buses after it, so you can see the next one straight away. Before, the tap sent returning riders to Home.
- Alerts sent before this change open Next bus instead of Home.
- Display only. No figures change.

## v1.47 (18 Dec 2026): Your stop
- Adding a bus in the Alerts tab now has an optional "Your stop" box, with a "Use my location" button that picks the closest stop on that route. Once a stop is picked, the time list shows when each bus gets to that stop.
- Saved buses with a stop show that stop's time and name in the Alerts tab and on Next bus, and the phone alert gives the time the bus reaches the rider's stop.
- Matching still uses the bus's start time, so buses saved before this keep working. A bus that has already left its first stop still alerts if it hasn't reached the rider's stop yet.
- Display only. No figures change.

## v1.46 (18 Dec 2026): Alerts tab
- New Alerts tab (bell icon) between School and Report. The alerts card moved there from Next bus, which now has a link to it.
- The Alerts tab is one card in steps: 1. your buses (add or remove, set times only, same list as My buses), 2. turn on alerts, then recent alerts. Buses saved as "Any" stay on Next bus but don't show here, since they don't get alerts.
- The Alerts tab lists the alerts this phone got in the last 7 days: cancelled in bold red, back on in bold green.
- Phone notifications now start with a red 🔴 CANCELLED or a green 🟢 BACK ON. Phones don't let a website colour or bold notification text, so the dots do that job.
- Display only. No figures change.

## v1.45 (18 Dec 2026): Cancellation alerts on your phone
- Next bus now has a "Cancellation alerts" card under My buses. Turn it on and your phone gets a notification when one of your saved buses is cancelled, often well before it's due. No app and no sign-up.
- Works in Chrome on Android straight away. On iPhone, add Bus Watch to your Home Screen from Safari first (iOS 16.4 or newer), then turn alerts on from there.
- If a cancelled bus is put back on, you get a second notification saying it's back on and should run.
- Alerts go out for buses saved with a set time, on the days you picked. Buses saved as "Any" don't get them.
- We only keep the phone's alert address and the buses you saved. Turning alerts off deletes both. No figures change.

## v1.44 (17 Dec 2026): Charts you can tap
- Every chart on the site has been redrawn. Tap or hover any bar or line to see that day, hour or month, with the full figures. On a phone, tap once to pin the details and tap elsewhere to close them.
- The Home chart can now show the number of trips cancelled or the share of trips, with a dashed line for the average.
- The day by day chart shows a 7-day average line on the longer views, shades weekends, and marks today as "so far". The late running view now leaves a day blank when not every bus was tracked that day.
- The weekday table is now a chart, the hour chart shades the morning and afternoon peaks, and the official on-time chart has clearer dates.
- Each route page chart works the same way. Display only, no figures change.


## v1.43 (17 Dec 2026): Behind the scenes, one daily email
- Internal only: the team's automatic Bus Watch emails (daily report, group posts, timetable checks, weekly numbers and run-time reports) are now sent together as one email each morning, grouped by topic. Nothing on the site or in any post changes.


## v1.42 (17 Dec 2026): School holidays notice
- The School tab now shows a notice during NSW public school holidays saying school buses aren't running and the day school goes back. It turns itself on and off using the Department of Education's published term dates. No figures change.

## v1.41 (16 Dec 2026): Easier to use on phones
- Home is shorter. Reports, late-running routes and the Sydney comparison now sit in a fold under the main figures, next to the other extra stats.
- Times show as 12-hour (7:15am) everywhere, including Near me, Next bus and School.
- Near me says "Finding stops…" while it loads, and each stop now shows where its buses go, so two stops with the same name are easy to tell apart.
- Next bus lists buses by when they're now expected, so a late bus no longer sits above one that's due sooner.
- The 14-day chart shades weekends grey, since fewer buses run then.
- Report: the Transport for NSW form is shown up front as where the report goes, and the route is picked from a list.
- The status dial says why it gave its rating, for example how many trips were cancelled against the Good mark.
- Removed a doubled "every route" link and a second row of day buttons. No figures change.


## v1.40 (17 Dec 2026): Prediction League data collection stopped
- The Prediction League's own server is paused. It no longer takes new players, predictions or daily points, and its background checks have stopped. Anyone who played can still delete their account. Saved points are kept. The rest of the site is unchanged.


## v1.39 (16 Dec 2026): Prediction League taken off the site
- The Predictions tab (the free points game) has been taken off the site for now. Old links ending in #predictions or #tip now open Home. The game's code and players' saved points are kept, so it can come back later. No figures change.


## v1.38 (15 Dec 2026): Weekly group roundup on Mondays, North Sydney group added
- The 9am group posts emailed to the Bus Watch inbox now cover six groups: North Sydney joins Manly, Mosman, Dee Why, Northern Beaches and Narrabeen, Mona Vale & Pittwater. North Sydney counts routes 100, 114, 144, 150X, 154X, 201, 225, 229, 230, 243, 246, 249 and 263, the Keolis routes with the most stops in North Sydney, Crows Nest, Neutral Bay, Cremorne, Cammeray, Kirribilli and Milsons Point.
- On Mondays the group posts are a roundup of the week just gone (Monday to Sunday) instead of the day before: cancelled trips, the most cancelled route, on time, the worst day and the week before for comparison. Other days are unchanged. The site's own figures are unchanged.

## v1.37 (14 Dec 2026): Tipping is now the Prediction League
- Reports: "Last 7 days" is now "Last full week", which covers the last whole Monday to Sunday week and leaves out today. It is now the period the report builder opens on, for the whole network and for a route. The preview, PDF, image and link all use the same week. A calendar week has no saved peak-hour split, so the week's PDF leaves out the peak vs off-peak chart. No figures are worked out differently; old links to the 7-day report open the last full week.
- Reports: "Last 30 days" in the report builder now counts whole days only, up to yesterday, for the whole network and for a route. The PDF, image and link match the preview. The PDF's peak vs off-peak chart still includes today so far, as the saved peak split runs to now, and it says so. Home's own share card is unchanged.
- The "How the Northern Beaches compares" table no longer ranks regions on a nearly empty day. Overnight and early in the morning its first tab shows yesterday's final figures, labelled "Yesterday", so it matches the Home card. It switches to today once a quarter of today's trips have run, usually around 8 to 9am. Display only, no figures changed.
- The free points game is now called the Bus Watch Prediction League. The tab reads "Predictions", and tips are now called predictions throughout, including the share image and share text.
- Old links ending in #tip still open the game; new links end in #predictions.
- Nothing about how the game works, scores or results has changed. Still free points only, with no real money.

## v1.36 (13 Dec 2026): Faster start to the daily videos
- The Facebook and Instagram videos (7am story, 5:30pm daily, Monday weekly) now count up the cancelled trips in about a second, with the service rating and the key facts on screen by about 2 seconds. Same card, colours and length; the finished card just holds longer.
- The videos now use a new set of eight easy, soft original tunes picked at random. The punchier funk and pop tracks are out of the mix (kept, not deleted).
- The question at the end of each daily and weekly caption has more wordings, so the same line comes round less often. Display only, no figures change.


## v1.35 (12 Dec 2026): Bus Farts, a silly game
- New page at nbbuswatch.github.io/bus-farts: a made-up bus seen from above. Drag the farter up and down the aisle, let one go and watch how many people smell it. You can also walk the aisle letting it leak, switch between air-con and open windows, and pull into a stop to let fresh noses on.
- Just for fun: made-up bus, made-up people and made-up air. It uses no bus data and nothing on the rest of the site has changed.

## v1.34 (12 Dec 2026): Who's playing (beta)
- The Tipping tab now lists everyone playing, by nickname only, latest tippers first. Your own nickname is highlighted.

## v1.33 (12 Dec 2026): Bus tipping gets a fresh look (beta)
- Your Wheel Nuts now show on a bus destination-sign scoreboard, with a short count when they go up or down.
- Making a tip is now 3 clear steps: when, what to tip on, and how many Wheel Nuts. Each kind of tip has a picture and a one-line explanation.
- Every answer shows a bar for how likely it is (Likely, Coin flip, Outside chance, Long shot) and what your stake would win.
- "How it works" is now short questions and answers, including what the odds mean.
- Your tips show as tickets, stamped Won, Lost or Back. Placing a tip shows a "Tip in" ticket. The top 3 on the leaderboard get medals.
- The scoreboard also shows when your next result is due, like "Next result 5pm Sun".
- Nothing about how tips, odds or results are worked out has changed.

## v1.32 (12 Dec 2026): More ways to tip (beta)
- New tips: a route over/under a number of cancelled trips, two routes head to head (which loses more; level gives your stake back), and the worst route of the whole day (routes level on top split the payout).
- The Tip tab is now called "Tipping", and the page "Bus tipping".
- Multis: put 2 or 3 picks in one tip. The odds multiply and every pick has to come in. Each pick needs a different route.
- Odds for the new tips are worked out from past days the same way as before (data/tip_odds.json).
- Odds are redone every morning, so they shift as days come in. Weekends, with few days so far, now lean on all days together until more weekends build up. Free points only, no real money.
- No figures elsewhere on the site are worked out differently.
## v1.31 (12 Dec 2026): Tip game nicknames and leaderboards (beta)
- The Tip tab now uses a nickname, with daily, weekly, monthly and all-time Wheel Nuts leaderboards. Still marked "Beta testing".
- Tips are settled every 10 minutes from the same cancellation counts the site shows. Free points only, no real money.
- No figures elsewhere on the site are worked out differently.
## v1.30 (12 Dec 2026): Tip game back on the menu, in beta
- The Tip tab is back in the menu, clearly marked "Beta testing" (badge on the tab, watermark on the page and on shared score images).
- Wheel Nuts are kept on your own device again. Nicknames and leaderboards are on hold for now.
- No figures elsewhere on the site are worked out differently.
## v1.29 (12 Dec 2026): Tip the buses (free points game, in testing)
- Being tested, so it isn't in the menu yet.
- New "Tip" tab, on phones and desktop: tip how many Keolis trips will be cancelled in a time slot (whole day, 6–9am, 9am–4pm, 4–7pm, after 7pm), across the whole network or on one route.
- Free points only ("Wheel Nuts"): 1,000 to start and 100 more each day you visit, kept on your own device. No real money, nothing to buy and no prizes.
- Odds come from past days of the same kind (weekday, Saturday, Sunday or public holiday), worked out once a day. Tips close 15 hours before the slot's first bus, and results are counted the same way as the rest of the site.
- Tips are only on routes, time slots or the whole network, never one bus or one trip.
- Share your score as an image with a receipt number (BW-…-SITE-TIP).
- No figures elsewhere on the site are worked out differently.
## v1.28 (12 Dec 2026): Tip game nicknames and leaderboards (in testing)
- Still being tested, so the Tip tab isn't in the menu yet.
- Players pick a nickname (no email or real name) to play. Wheel Nuts and tips are now kept on the game server, so they carry across devices with a personal code and can't be fiddled.
- Leaderboards for today, this week (Monday to Sunday), this month and all time, ranked on Wheel Nuts won. Each shows the last period's winner.
- Results are counted on the server the same way as before. Players can delete their nickname and tips at any time.
- No figures elsewhere on the site are worked out differently.
## v1.27 (12 Dec 2026): Shorter posts, random hooks
- Every Facebook and Instagram caption, and every group post, is now 400 characters at most. Extra lines and hashtags drop first; the hook, question, link, follow line and receipt always stay.
- The opening hook is now picked at random each day (never the same kind as yesterday). Milestones, like the worst or best day since tracking began, still always lead.
- Wording only; no figures are worked out differently.
## v1.26 (12 Dec 2026): Sharper surfer face, Santa hat for Christmas
- Display only; no figures are worked out differently.
- The surfer face on the site's share cards, the daily and weekly Reels, the 7am story and the group cards is redrawn in higher quality, with every mood (and the rain, storm and hot weather looks) updated.
- From 1 to 25 December he swaps his blue cap for a Santa hat. The cap is back from 26 December.

## v1.25 (12 Dec 2026): Morning story has its own look
- Display only; no figures are worked out differently.
- The 7am Facebook and Instagram story now has a "MORNING UPDATE" banner and its own violet colour, so it can't be taken for a copy of the 5:30pm daily Reel (blue) while both are showing. The daily Reel, Monday weekly Reel, group cards and Saturday time-lapse are unchanged.

## v1.24 (12 Dec 2026): New look
- Display only; no figures are worked out differently.
- Clean line icons in place of emoji, and the Inter typeface across the site and route pages.
- Home opens with one card for "Keolis buses right now": the dial, its rating and the weather side by side.
- New "Last 14 days" chart of cancelled trips on Home, and a day-by-day chart on every route page.
- Overnight, before the first bus is due, Home shows yesterday's final figures and rating instead of zeros.
- Shorter notes under each section; one blue colour for every selected button; route pages now match Home's width, header and link style.
- The school map opens on the whole peninsula, and the tab bar no longer stretches across wide screens.

## v1.23 (11 Dec 2026): 26 Nov left out of worst routes and regions; area names for regions
- **Counting change** (from 11 Dec 2026): the 30-day worst-routes table (by cancelled and by late) and the 7- and 30-day regions tables now leave out 26 Nov, which was only partly tracked, matching the route pages and posts. These tables are rebuilt from the saved daily records at every update, so all days in them were recalculated. The Home page's 30-day and all-time totals still include 26 Nov, as noted there.
- The regions table now shows the main area each operator runs buses in under its name (for example "Busways R1: Penrith and Blacktown"), so names like "CDC NSW R4" make sense.

## v1.22 (11 Dec 2026): Easier-to-read wording and layout
- Times on the main page now use the 12-hour clock (8:14pm), matching the route pages and the "Updated" time.
- Clearer table headings and notes: worst routes (Trips / Cancelled / Late, with "Late" explained), latest-running
  routes ("Avg late"), the regions table (explained "Late start") and longest waits (what the wait measures, and
  that the top card only counts routes that usually run at least hourly).
- The regions table now ranks on the exact cancellation rate; before, close rates could appear out of order.
- "How this is measured" now lists the definitions first, then every change to the counting in date order.
- One name, "already cancelled for later", for trips marked cancelled before they're due.
- Smaller wording fixes: tab names (Next bus, School), visit count with a comma, report period lines, route page notes.
  No figures changed.

## v1.21 (11 Dec 2026): Clearer notes on where the figures come from
- New "Accuracy and corrections" note under How this is measured, and a short line in the footer of every page:
  cancellations and lateness are worked out from Transport for NSW's live feed, which can contain errors, so
  they're estimates, not official figures. Errors can be reported by email and will be corrected and noted here.
- PDF reports now say the same in their "How this is measured" box, with the TfNSW credit and that Bus Watch
  isn't affiliated with or endorsed by Keolis Downer or Transport for NSW.
- While there's less than 30 days of tracking, "last 30 days" labels now say how many days are really covered
  (e.g. "last 30 days, but tracking began 27 Nov, so 15 days"), and the worst-routes tables say "since tracking
  began". They switch to a true rolling 30 days by themselves once 30 days are tracked (25–26 Dec 2026).
- One-trip reports (page, PDF, image and share text) now show cancellations and crowding only, not lateness,
  so a report can't point to the regular driver of a trip. Route and network reports keep their late figures.
- The bus position log kept for the time-lapse video now records each bus under a code that changes every day
  instead of its fleet number. Older days in the log are converted the same way.
- The untracked-bus log (buses seen on the road with no trip, kept for checking ghost buses) uses the same
  daily codes instead of fleet numbers, older days included.
- "Latest-running trips today" (Home tab and today's PDF) is now "Latest-running routes today, by time of day":
  lateness grouped by route and part of the day (before 6am, 6–9am, 9am–4pm, 4–7pm, after 7pm), e.g. "199, 6–9am:
  5 of 9 late, average 14 min". A group shows only with 3+ tracked trips and 2+ late, so no single run is listed,
  on the page or in live.json. How lateness is counted is unchanged.
- The trip stats file (trip_stats.json) no longer holds each timetabled trip's late record: "tracked" and "late"
  are left empty for every trip, so the Next bus "Usually" line no longer says how often a trip leaves late, and
  the best-buses table shows "Standing room+" instead of "Left late". Today's live lateness on each bus, route
  and network late figures and the grouped latest-running list are unchanged.
- Post and report wording now says the figures are "worked out from Keolis's own live data, published by TfNSW"
  rather than "Keolis's own figures", since Bus Watch does the sums.
- **Counting change (from 11 Dec 2026, today recalculated):** a cancelled trip next to a timetable break of more
  than 3 hours is now listed as "end of run" instead of a wait. It had shown a 682 min wait on route 263 on 11 Dec,
  because that stop only has three trips a day. No earlier day had a case like this.
- Everything else in this release is display and wording only.


## v1.20 (11 Dec 2026): Stats is now the Home page
- The site now opens on the live dial and today's figures, under a tab called **Home**. The old Home tab
  (today's and next buses) is now called **Next bus** and sits beside it. Old links to the Stats tab still open Home.
- Refreshing the page now stays on the tab you were on. Display only; no counting change.


## v1.19 (11 Dec 2026): Better-looking PDF reports
- PDF reports (whole network, one route, one trip) have a new design: a cover with the headline cancellation rate,
  the service rating on the live dial's five-step scale, a small day-by-day chart, four key figures and an
  "At a glance" list of the main points (worst and best day, peak vs off peak, busiest hour, and so on).
- Charts are now drawn straight into the PDF, so they stay sharp when zoomed or printed: daily bars coloured by each
  day's rating with the average marked, an on-time line with the rating bands shaded, start-hour bars with the peaks
  shaded, weekday and peak comparisons as bars, and small bars beside the tables.
- Files are much smaller (about 40 KB instead of up to 15 MB), so they download quickly on a phone.
- The "Longest wait" figure in today's PDF now matches the Stats page (routes that usually run at least hourly).
  Display only; no counting change. Refs stay on the header, every footer and every chart.


## v1.18 (11 Dec 2026): Phone layout tidy-up
- Phones: tables now fit the screen (the waits table folds the times and usual gap under each row), the status
  word under the dial is dark text with a coloured dot, and the header is the same on every tab.
- Home: "Network right now" sits at the top; the Install button moved below the bus card.
- Near me: stop search comes first, the bus-number search second.
- Stats: "On time today" label; the "Longest wait caused" tile skips routes that run less than hourly (it shows the
  longest wait on a route that usually runs at least hourly); long tables show 5 rows with a **Show all** button;
  "Cancellations for every route" is a plain link. Display only; no counting change.
- Route pages: same logo header and tab bar as the main site, black "Live times" button, wait shown first.


## v1.17 (11 Dec 2026): Reports
- Stats tab: one **Reports** card with clear steps: 1 what (whole network / one route / one trip), 2 which route,
  3 which trip, then the period, then **Download PDF**, **Make an image** or **Copy link**. Trip reports cover one
  timetabled service (e.g. the 7:49am 199 to Manly) on every day it ran since tracking began: days cancelled and which,
  left late, standing room or fuller, and the trips either side (refs `...-SITE-J<route>-<HHMM>`).
  Links: `#report=net&p=<today|7|30|all>`, `#report=<route>&p=<7|30|all>`, `#report=<route>&t=<towards>@<HH:MM>`.

## v1.16 (11 Dec 2026): Route reports
- Stats tab: new **Route report** card near the top. Pick any route and 7 days, 30 days or since tracking began:
  cancelled, rate, on time, worst day, day-by-day chart, the trips most often cancelled, and recent cancellations.
  "Create image" makes a shareable card (ref `BW-<ddmmyy>-<HHMM>-SITE-R<route>-<7|30|A>`); reports can be linked
  with `#report=<route>&p=<7|30|all>`. Display only; no counting change.
- **Download PDF report** for any route and period: summary, daily cancellations and on-time charts, cancellations
  by start hour, day-by-day table, trips most often cancelled, recent cancellations and how it's measured. Made in
  the browser (jsPDF, MIT licence, self-hosted in `assets/vendor/`); ref in the header, every footer and every chart.
- **Download a report (PDF)** for the whole Keolis Northern Beaches network: today so far, last 7 days, last 30 days or
  since tracking began (refs `...-SITE-NT / N7 / N30 / NA`). Also on the "Share these numbers" card.

## v1.15 (11 Dec 2026): Record-day face

- The face on the daily and Monday Reels has a new top level. When the number of cancelled trips beats every earlier day (or every earlier full week, on Mondays) since tracking began on 27 Nov, the face goes red, screams and has steam coming out its ears. No figures change.
- Every automatic post is now checked and OK'd before it goes up.
- Daily posts end with a question for the comments, naming the day's worst route where there is one. Days with no cancellations now say so instead of a blank "about none".
## v1.14 (8 Dec 2026): Replacement buses no longer counted as ghosts; "No GPS seen" label

- **Counting change (from 9 Dec 2026):** a trip with no bus seen is no longer counted as a suspected ghost bus when Keolis ran a replacement for it. The live feed shows a replacement under a new trip number (a timetabled trip's number with "_2" added), so the trip it stood in for looked like it never ran. A replacement bus on the same route and direction, first seen from 5 minutes before to 20 minutes after the trip was due, now clears that trip (one trip per replacement, the closest in time). On 7 Dec this would have cleared 3 of 140 suspected ghosts (174X 7:54am, 114 4:16pm, 100 5:44pm). Days before 9 Dec were not recalculated.
- Wording: live times now say "No GPS seen" instead of "No bus seen" / "Suspected ghost bus" for these trips, because some are buses running with their tracker off. No figures change.
- Fix: each evening, once the live feed started listing the next day's trips, an empty "tomorrow" row was saved. That halved the next weekday's average on the Stats page and added a day to "Tracking since". Future days are now skipped. No actual counts were affected.

## v1.13 (7 Dec 2026): Clearer "30 days" label in posts; weekend & public holiday label

- **Counting change (from 7 Dec 2026):** each day's totals are now locked once the day is finished and its trip-by-trip record is saved (after 4am the next morning). Before, the previous day was re-worked all through the next day from the latest Transport for NSW timetable, and when a new timetable came out it could drop trips that had already run. That happened to Sunday 6 Dec, which lost 7 late-night trips that ran (BN1, 144 and 199) at 2:54pm on 7 Dec. Sunday 6 Dec has been put back to its correct figures, 10 cancelled out of 2,455 trips, which match the trip record and the 7 Dec morning story and weekly post. No cancellations changed and no other past day was affected. 7 Dec is the first day locked this way, on the morning of 8 Dec.
- Look: daily posts and the 7am story on weekends now carry a small "WEEKEND" label in the blue bar, and NSW public holidays show the holiday's name (e.g. "CHRISTMAS DAY"). No figures change.
- Wording: on the site's "Share these numbers" image for the last 7 days, the "Worst route" line now says the period it covers ("Worst route since 26 Nov"), because that route comes from the longer worst-routes table, not just the last 7 days. No figures change.
- Wording: while Bus Watch has less than 30 days of data, the Instagram caption's 30-day line now says where it starts ("Since 27 Nov: …") instead of "Last 30 days", which on 6 Dec covered only 10 days. No figures change.

## v1.12 (6 Dec 2026): Data licence and detailed history

- Licence: the figures and history Bus Watch calculates are now shared under CC BY-NC 4.0, so anyone can reuse them for non-commercial purposes with credit; commercial use needs permission. Transport for NSW's own open data is unaffected and stays available from Transport for NSW under CC BY 4.0. Noted on the site and route pages. No figures change.
- The detailed per-trip history behind the route pages is moving to a private store. The site, route pages and every published figure stay exactly the same. No figures change.

## v1.11 (6 Dec 2026): Fairer longest waits; ghost buses off the daily post

- **Counting change (from 7 Dec 2026):** "longest wait" (posts, site, route pages' Wait column) now ends when the next bus on the same route leaves the same first stop, whatever its destination. Before, only buses to the same destination counted, which overstated some waits: on 6 Dec the 155 to Bayview Gardens showed 239 min, but 155s to Mona Vale left the same stop at 10:22am and 12:21pm. Grouping by stop also stops buses leaving a different stop from hiding real waits (e.g. 4 Dec, 172X to Wynyard at Warringah Mall: 81 min, previously hidden by 172Xs starting at Seaforth). Earlier days were not recalculated.
- **New audit log (ghost-bus check):** data/history/untracked/<date>.csv logs, every few minutes, buses out on the road in the Northern Beaches and Lower North Shore (not at a Keolis depot) that aren't attached to any known passenger trip, with where they are, any trip/route the feed gave, and what we know of the bus (Keolis today, Keolis before, CDC, or unknown). Every bus in the area is logged, because buses move between depots and regions. A second file, <date>-swaps.csv, notes when a bus number starts reporting from a different device, or a device turns up on a different bus number (for example equipment moved from one bus to another), so those trips can be matched up. It will be used to tell suspected ghost buses that ran without being logged from trips that never ran. No figures change.
- **Daily post:** suspected ghost buses are left off the 5:30pm daily (Sunday 6pm) Reel, card, Facebook text and Instagram caption until the ghost-bus check is improved, because the count can include faulty trackers. From 6 Dec evening they are also left off the 7am story; the site still shows them, with its note on faulty trackers. No figures change.

## v1.10 (6 Dec 2026): Ghost buses no longer over-counted

- Wording: "longest wait" and the route pages' "Wait" column now say they are measured to the same destination, not just the same direction. Buses on the same route to a different destination may have run in between (e.g. 6 Dec, 155: no bus to Bayview Gardens 9:22am–1:21pm, but 155s to Mona Vale ran at 10:22am and 12:21pm). No figures changed.
- **Counting change (from 6 Dec 2026), corrected 5 Dec:** a trip only counted as "bus seen" when the bus reported both its fleet number and its position. Some buses report without one of those, so trips they actually ran were being counted as suspected ghost buses. Now any bus reporting on a trip counts as seen. On 5 Dec, 51 of the 137 Keolis trips counted as ghost buses had a bus reporting how full it was on that trip, so the 5 Dec Keolis figure is corrected from 137 to 86. That may still be a little high, as some buses report neither. 4 Dec and the CDC figures for 4 and 5 Dec could not be rechecked and are left as they were, so they are likely too high. The on-time figure from 6 Dec uses the same fix.
- The 5 Dec correction (137 to 86) had only reached the site's notes, not the saved daily ghost bus record, which still said 137. Fixed on 6 Dec, so every page and post now uses 86.
- **Counting change (from 6 Dec 2026):** "trips checked" for ghost buses now only counts trips the bus-position feed was read often enough to judge (twice since departure). Before, trips that couldn't be judged were still counted as checked, which made the ghost-bus share look slightly lower than it was.
- **New audit log:** data/history/feed_checks.csv counts, each day, Keolis trips in the live feed that were added on the day or aren't in our copy of the timetable. It's a check that cancellations aren't just trips swapped for replacements, and that our timetable copy is up to date. No figures change.
- **Worst routes table:** now says it includes 26 Nov (only partly tracked), which is why its totals can differ slightly from the route pages, which start from 27 Nov (e.g. 177X shows 12 of 97 in the table and 12 of 90 on its page). No figures change.
- **One standard daily release:** the 5:30pm daily (Sunday 6pm) now goes up as the same 10-second Reel on Facebook and Instagram (Facebook used to get a still image). The Reel uses the standard ticket look: blue Northern Beaches Buses bar, day and time and the receipt ref inside the ticket, with the cancelled count ticking up to the day's figure. If Facebook won't take the Reel, the still image goes up instead, as before. Reels now use the finished card as their cover picture on Facebook and Instagram; before, the cover was the opening frame, which showed "0" trips cancelled. The Instagram caption's "Worst route this week: 144 (100)" now reads "Most cancelled route, last 7 days: 144 (100 cancelled)". The 7am story is unchanged. The Monday week in review now uses the same Reel format in a teal ticket (marked "Week in review"), also on both Facebook and Instagram, with the period covered shown inside the ticket; its text says "Most cancelled routes: 144 (104 cancelled), …" instead of a bare number. No figures change.
- **Wording:** "How this is measured" now says suspected ghost buses "may not have run" rather than "probably didn't run", as some turned out to be buses that did. No figures change.

## v1.9 (5 Dec 2026): Every Facebook post now has its image

- **Same format every day on Facebook:** the daily summary and the Monday week-in-review now always go up on Facebook with their image. Before, Facebook only got the image on really bad days and was text-only the rest of the time, while Instagram always had it. The morning story and hand-made posts already had images. No figures change.

## v1.8 (5 Dec 2026): Fairer regions table, corrected 26 Nov wait, true visit count

- **Counting change (all-Sydney regions table, from 6 Dec 2026):** for the other operators, a trip that was marked cancelled and then ran after all (reinstated) is now taken off their cancelled count, as Keolis's already was. Before, other regions kept counting those trips, which made them look slightly worse than Keolis. Earlier days are not recalculated.
- **Corrected (26 Nov 2026):** the longest wait for 26 Nov was shown as 218 minutes (182 to Powderworks Rd). That came from an old bug that counted a normal break in the timetable as a wait caused by cancellations. The correct figure is 120 minutes (199 to Manly), worked out again from that day's saved trip records. 27 Nov was checked and was already right.
- **Route pages, "Wait" column:** when a cancelled trip was the first or last of its kind that day, the column now says "none earlier" or "none later that day" instead of a bare dash, so it's clear nobody got a bus that way rather than the wait being unknown. No figures change.
- **Find a bus after midnight:** buses on late-night trips that run past midnight now stay on "Find a bus" instead of disappearing at 12am. No figures change.

## v1.7 (5 Dec 2026): Fairer on-time figure, ghost buses counted overnight

- **Counting change (from 6 Dec 2026):** on time and late now only count trips that a bus actually reported its position on. The live feed gives nearly every trip a "running on time" style reading, even when no bus is being tracked on it (it's then just the timetable), so those trips, including suspected ghost buses, were being counted as on time. They now count as neither on time nor late. Expect the on-time figure to read a little lower from 6 Dec. Days before 6 Dec are not recalculated. The all-Sydney regions table keeps the old basis, because bus positions are only checked for Northern Beaches routes, so every region is still measured the same way there.
- **No more lost overnight data:** if saving the latest figures to the site failed, it used to be skipped quietly, and anything not saved was lost when the collector restarted (this happened from 11:32pm on 4 Dec to about 2am on 5 Dec). Saving now retries and recovers by itself, and any failure is logged. No figures change.
- **Counting change (from the night of 5–6 Dec 2026):** suspected ghost buses are now checked on late-night trips too. Before, the check stopped at midnight, so the last few trips before midnight and every after-midnight night bus (timetabled as part of the previous day) were never checked. They are now checked until 4am and counted in the day they belong to. Daily ghost-bus totals from 6 Dec on will be a bit higher because of this. Earlier days are not recalculated.

## v1.6 (5 Dec 2026): Cancelled trips in context, morning story shows today

- **Contact email:** Bus Watch now has its own email, nbbuswatch@gmail.com, shown in the footer of every page and in a new Contact box at the top of the About tab. No figures change.
- **Ticket images carry their own ref:** the daily ticket and 7am story now show the day, time and receipt ref inside the ticket, and the running "No. 009" ticket number is gone (the ref does that job). Busy mornings squeeze the story's rows so everything fits. No figures change.
- **Counting change (route pages, from 5 Dec 2026):** route page totals and on-time figures now start from 27 Nov and leave out 26 Nov, which was only partly tracked, the same as posts. 26 Nov still shows, labelled, in the day-by-day table. Every route page is rebuilt this way, so no route mixes the two methods. The site's network-wide figures are unchanged.
- **Fairer "normally every N min":** when a cancellation causes a long wait, the "normally" figure is now the timetable's own gap at that time of day, not the average across the whole day. The old way could make an evening wait look worse than it was (e.g. "normally every 20 min" when the timetable gap was 80). No cancellation counts change.
- **Tied worst routes are all named:** if two or more routes share the most cancellations, posts and images name them all (e.g. "144 & B1") instead of picking one.
- **7am story now shows this morning, not yesterday:** "As at 7:02am" in big type, then "So far today" (trips cancelled out of trips due since the first bus, on time, longest wait with its clock times, suspected ghost buses), then "Cancelled for later today" (trips TfNSW has already cancelled for the rest of the day, how many fall in the 6–9am peak, and the worst-hit routes with their times). The dial shows the service over the last 60 minutes. Yesterday's whole-day result is one line at the bottom, labelled with its date. If live data is more than 30 minutes old the story falls back to yesterday's result rather than show old figures as "right now". No figures change.

- **Route pages show what did run:** the "Recently cancelled" table only lists trips that didn't run, so a cluster of cancellations could look like nothing ran. Above the table there's now a line per day ("155 of 166 trips ran, 11 cancelled"), and each cancelled trip has a "Wait" column showing the last bus that ran before it and the next one after, in the same direction (e.g. "8:43am → 9:29am (46 min)"). No figures change.
- **Clearer labels:** on route pages, cancelled buses after midnight now say which day's service they belong to (e.g. "5 Dec (4 Dec night bus)"), since they're counted in that day's figures, and the cancelled-trips table now fits on a phone screen (the Wait column was cut off). On the Stats tab, 26 Nov is marked as a part day on the daily chart, and the Totals note says the 30-day and all-time columns include it. No figures change.

## v1.5 (4 Dec 2026): Changelog, ghost buses

- **Owner admin page (behind the scenes):** a private status page with switches to post now, skip or pause automatic posts, and mark days on the charts. It can't change any figures; every switch is logged in data/admin_log.csv. No figures change.
- **Earlier buses keep their status:** live times used to show "No live data" for any bus that left more than 3 hours ago. Those buses now keep showing how they left ("Left on time", "Left 7 min late") for the rest of the day, and finished trips say "Ran up to X min behind" instead of "Now X min behind". Covers Keolis and the CDC crossover routes. Suspected ghost buses stay marked as ghosts all day too, so they never turn into "Left on time". The older trips come from a separate small file (data/departed.json) that the page re-downloads only when a newer copy is out (about every 5 minutes), so it never falls behind the live times. Ghost buses due over an hour ago say "Was due at 08:40" instead of "Due 200 min ago". No figures change.
- **Faster loading:** the page now downloads its data all at once instead of one file after another, shows the headline numbers first and fills in the rest as it arrives, and only re-checks rarely-changing information (routes, depots, stops, school buses) every 30 minutes. It also stops refreshing while the page is in the background. On a slow phone connection the headline numbers now appear in about 2.5 seconds instead of 7. No figures change.
- **My buses on Home:** save the regular buses you catch (route, direction and time) on your phone. Home shows today's status of each one (on time, late, cancelled with the next bus, suspected ghost, or not running today), with a warning at the top when one has a problem. A single bus saved earlier carries over. Each saved bus has its own days (weekdays, weekends, every day, or picked days). Home shows only today's buses, grouped into morning and afternoon, with the rest under "more on other days".
- **Simpler My bus tab:** shows the last bus and the next 6, with "Show more buses". Each bus is one line, and you tap it for details (stops, history, crowding, alert). The "Today so far" strip and the app card are gone, and "Most reliable buses" folds away. The intro under the logo is hidden on Home.
- **New figure: ghost buses** (from 4 Dec 2026, part of that day only; past days not recalculated). A trip 5+ minutes past departure that isn't cancelled, but no bus has reported its position on it. Only judged while the bus-position feed is working. Some will be real buses with a broken tracker.
- Live times (Home, My bus, Near me) show these trips as "No bus seen" with an animated ghost, for up to 30 minutes after they were due.
- The 5:30pm daily post (Facebook text and Instagram caption) gets a 👻 ghost buses line, and the daily Reel a ghost buses row with the ghost.
- The 7am morning story now shows yesterday's suspected ghost buses too, with the same footnote (first shown on 5 Dec, covering 4 Dec from 6:24am).
- In posts, ghost buses are labelled "Suspected ghost buses*", with a footnote that some may be real buses with a faulty tracker.
- Ghost buses are not yet taken out of the on-time figure. Daily ghost counts are saved in data/history/ghosts_daily.csv.
- Every 30 minutes, a read-only check looks at what's on the Facebook Page today and flags anything posted twice (e.g. the morning story arriving both from the code and from Instagram's share-to-Facebook setting). The result is saved in posted.json for the daily check-up.
- Instagram Reels (the 5:30pm daily and the Monday weekly) are now silent: no music or backing track.
- Started this changelog, filled in back to day one from the project history.
- **Post images say where they're from:** every image now reads "Northern Beaches buses" (the daily ticket and morning story headers, the Reels, and the other card styles), with a footer naming the Northern Beaches bus network (Keolis Region 8) on every image.
- **Date stamps on every image:** the year is on every date, "last 7 days" figures show their dates (e.g. "Last 7 days, 27 Nov – 3 Dec", or "Since 27 Nov" while there's less than a week of data), and the weekly header shows the year. The daily ticket and morning story carry a running ticket number (No. 001 = 27 Nov 2026).
- **Counting change** (posts only, from 4 Dec 2026): 7- and 30-day figures in posts skip 26 Nov, which was only partly tracked. Past posts aren't changed.
- **Post copies:** after each post goes up, an exact copy of its text and image is kept in data/social/copies/ (last 30 days), ready to paste into Facebook groups.
- **Receipt numbers:** every post now has its own reference (e.g. "Ref BW-041226-D": date, then D daily, S story, W weekly), stamped on the image or Reel and at the end of the post text. Each reference is saved with the exact figures and data behind that post, so any query about a post can be checked later.
- **Receipt numbers on site share images:** images made with "Share these numbers" now carry a reference too (e.g. "Ref BW-041226-0743-SITE-7": data date and time, then T today, 7 or 30 days), on the image, in the copy text and in the file name. The date on these images now includes the year.
- **Permanent figure log:** every data update's headline figures are saved in data/history/snapshots/ (one file a month), so any receipt number can be checked later, even after the monthly tidy-up.
- **Monthly tidy-up:** on the 1st of each month the site's file history is squashed into one commit, so the project stays well under GitHub's size limits. The site and data don't change.
- Known issue: about 110–120 trips a day (around 3.5%) have no bus reporting on them and aren't
  marked as cancelled ("ghost buses"). These currently count as on time. Separate counting is being looked into.

## v1.4 (30 Nov 2026): Fairer figures, Reels, copyright

- **Counting change:** today's figures only count trips that were already due to leave. Trips Keolis
  cancels hours ahead are shown separately as "cancelled ahead" rather than inflating today's count. Applies to Keolis, CDC and route pages.
- **Counting change:** on time now uses the Transport for NSW window (up to 5:59 late), and today's on-time figure only counts trips already due.
- **Counting change:** no more fake "longest waits" at normal timetable breaks (e.g. the last peak-only trip before the evening run).
- **Counting change:** "1 in N" comparisons are like for like (weekdays vs usual weekday, weekends vs weekends).
- Near me uses a 6+ minute late cut-off; the Home card shows early buses, with a note that the feed doesn't report early running well.
- Route pages: cancelled-ahead split from missed trips, 1-in-N rates, an early-days note and a better phone layout.
- Facebook posts are now text-first: the daily post leads with the longest wait or worst route, quiet days get one line, and the card image only goes up on very bad days. Fixed a crash in the daily post.
- Instagram: the 5:30pm daily post is now an animated Reel with music, with its own backing track so it's never silent, plus a fade-out.
- Clearer follow lines on posts ("tomorrow's numbers", "next week's review").
- Added a copyright notice and an all-rights-reserved licence.

## v1.3 (29 Nov 2026): New look, route pages, Instagram, weekly email

- New logo, app icons, header and social share image.
- Automatic 7am Facebook morning story with yesterday's result, in an Opal-blue ticket style: peaks, longest wait, vs the day before, last 7 days.
- Daily and weekly posts compare like with like (weekdays vs weekdays, weekends vs weekends). Cancellations in posts shown as "1 in N trips".
- Daily post image is the Opal-blue ticket; new teal weekly design with a 7-day chart. Weekly post moved to 9am Monday, starting from 27 Nov (the first full day of data); the Sunday daily post moved to 6pm.
- Posts also go to the linked Instagram account, with the Monday weekly as a Reel.
- Facebook token health check every 30 minutes, with a plain-English diagnosis, including whether Instagram is linked. Dead tokens are flagged.
- Monday weekly digest email: post stats, Facebook errors, and Transport for NSW network changes (routes, operators, depots).
- A page for every route, plus a sitemap and robots.txt, daily submission to Bing, and Google Search Console set up.
- Depots: a permanent rolling memory with a route-based fallback, so every Keolis bus gets a depot.
- Find a bus shows the bus type (articulated, rigid, double-decker, electric), make and model, air-con and wheelchair access.
- New, simpler Home screen ("Is my bus running?", saved bus, network line), opening on Near me by default. My bus folded into Home. About moved to the bottom of the page.
- Stats on one screen with a Keolis / CDC switch, and a shorter page with a "More stats" section.
- Route numbers link to their route pages; Home buttons on route pages, the routes list and the install page.
- Visitor counts for tabs and the install page.
- Attribution: CC BY 4.0 licence link, figures noted as calculated, one-line independence statement.

## v1.2 (28 Nov 2026): Status dial, Near me, Find a bus, social images

- Live status dial (Good to Extremely bad), based on the last hour's cancellations and on-time running, with a "Buses right now" label and the reason for the rating.
- Near me tab: the closest stops by location or search, with the next hour of buses and their live status.
- Find a bus: look up a bus by fleet number, see the bus number on each trip, its position between trips and its depot.
- New tab bar with icons, fitting all tabs on a phone screen.
- Daily post moved to 5:30pm; week in review on Monday 8am; varied tone lines (disappointed on bad days), emojis and hashtags.
- Post images: a rating dial in the corner, many layouts and colour styles that don't repeat, and the time the figures were collected.
- Driver compliments go to Keolis only. Facebook post failures are recorded.
- Bug fixes and layout tidy; Stats charts kept inside the page width.
- Side projects Incident Watch and Shark Watch were tried here and removed.

## v1.1 (27 Nov 2026): Tabs, CDC tracking, Facebook posts, reporting

- **Counting change:** fixed the partial first day, the dates of after-midnight trips, and trips that were cancelled then reinstated.
- **Counting change:** added a glitch filter (readings over 90 minutes late ignored) and made clear the headline figures are Keolis Region 8 only.
- **Counting change:** CDC NSW (Region 14) routes through the Northern Beaches tracked separately, found by stop location, and never added into Keolis figures.
- Tabs, including My bus: is my bus running, the next bus, reliability and crowding.
- School bus finder: route, stop, times and map.
- Installable web app with an install page and help for different browsers; Telegram cancellation alerts.
- Automatic social posts: daily 5pm Facebook summary (today, last 7 days, last 30 days) and a weekly worst-routes post.
- Report a problem / compliment a driver: emails to Keolis with your local MP picked from the route, or one tap to the Transport for NSW form.
- New site address: nbbuswatch.github.io. Facebook cover image.
- Weather and rain warning strip; GoatCounter visitor counter (no personal data).

## v1.0 (26 Nov 2026): Launch

- Started collecting the Transport for NSW live bus feed every 5 minutes.
- Cancellations, lateness (measured at the first stop, as Transport for NSW does), average and peak lateness, and the routes with the most lateness.
- **Counting change:** school services excluded from all figures.
- Official Transport for NSW on-time running history, downloaded monthly, and a Sydney-wide cancellation benchmark.
