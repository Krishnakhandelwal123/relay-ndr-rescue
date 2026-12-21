# Relay design system

Design specification for review. See [screen layouts](ui-design.md) and [acceptance checks](ux-acceptance-criteria.md). The operator's most frequent decision is whether a case needs intervention. The customer's most important question is whether a change actually took effect. Give those answers first.

## Identity

The Relay mark uses two open right angles on a 24-unit square. One starts at the upper left, the other at the lower right. Their inside ends align around a four-unit square of negative space, suggesting a parcel passing between two hands. Use a single solid color at 16 px. At 24 px and above use navy and teal on light surfaces or white and mint on navy. Keep one stroke width of clearance. Pair with the word **Relay** in semibold mixed case. The mark is decorative beside the wordmark. An icon-only home link has an accessible name.

Use a slim navy navigation band, a fine vertical rule at the selected shipment and one consistent timeline motif. An open circle means awaiting evidence, a check means verified and a parcel icon marks a separately evidenced delivery. Avoid celebratory animation, gradients, decorative charts and patterned chat wallpaper. Reserve mint for selection, a customer bubble or a specific positive action.

## Semantic palette

| Role | Light | Dark | Usage |
|---|---|---|---|
| Canvas | #F4F7F8 | #0B1928 | Page or chat background |
| Surface | #FFFFFF | #14283B | Queue, sheet, incoming chat, dialog |
| Strong ink | #10243B | #EBF3F8 | Titles, values, body |
| Muted ink | #506174 | #B2C4D2 | Dates, helper text, unavailable reason |
| Primary and focus | #00695F | #65E8CF | Links, selection indicator, focus and main button fill |
| On primary | #FFFFFF | #10243B | Main button text and icon |
| Selected surface | #D9F8EE | #163B3D | Active row and outgoing chat with strong ink |
| Separator | #DBE3E9 | #31465A | Decorative rules only |
| Control outline | #697E90 | #7895A7 | Inputs, checkbox edges and graph markers |
| Verified | #14613D | #89E8B1 | Check and explicit verified action label |
| Attention | #854800 | #FFC780 | Clock, uncertain result or desk review |
| Failure | #A0263A | #FFA5AD | Rejection, error and return warning |
| Information | #254FA2 | #9AC4FF | Owner, pending or in-progress status |

Use status inks directly on neutral surfaces. On selected rows put status labels on a neutral surface. Light primary on white measures 6.59:1, dark primary on navy 10.46:1. The lowest specified normal text contrast on light canvas is 5.91:1 and on dark surface is 8.05:1. Control outlines measure 3.91:1 and 4.77:1 respectively. These are calculated color pairs. Verify rendered combinations separately. Target at least 4.5:1 for normal text and 3:1 for active boundaries, focus and chart distinctions. Respect forced colors. System theme is the default with light and dark overrides. Do not invert chart colors mechanically.

## Type and layout

- Self-host Inter for Latin, Noto Sans Devanagari and Noto Sans Tamil for their scripts with system sans fallback. Use weights 400, 500 and 600. Limit font downloads by script. Use tabular numerals in metrics, timestamps and aligned INR values.
- Type sizes in px at default text size, implemented in scalable units. Page title 26/34, section title 18/26, primary statistic 30/38, operator body 14/21, secondary detail 13/20, customer text and inputs 16/25. Allow at least 1.6 line height for native scripts. Never truncate a warning, confirmation or primary action. No all-caps tracking on non-Latin scripts.
- Spacing steps 4, 8, 12, 16, 20, 24, 32 and 48. Use 8 between related items, 16 within panels and 24 between sections. Desktop page inset 24, mobile 16. Navigation height 56. Table rows at least 48, queue previews 76 and touch targets 44 × 44. Increase heights for zoom and wrapped content.
- Radii 6 for small controls, 10 for panels, 14 for sheets and bubbles, full round only for compact status tokens and avatars. Flat adjoining panels with 1 px separators. Popovers cast a navy shadow at 12% opacity, 4 px vertical offset and 16 px blur. Dialogs use 18%, 12 px and 32 px. No shadows on every metric.
- Use one outlined Lucide icon family at 16 or 20 px with consistent strokes. Add labels for high-consequence actions. Decorative icons are hidden from assistive technology. Never use a green check for a queued request.

## Component behavior

| Component | Rest and interaction | Waiting, errors and disabled states |
|---|---|---|
| Button | One filled primary per action group. Secondary outlined. Underline text links on hover. Pressed adds an inset outline. Destructive choice spells out the consequence. | Preserve label width with progress text, prevent duplicate activation and announce completion. Explain blocked actions inline. Keep STOP independently reachable. |
| Field and combobox | Permanent visible label, hint and current value. Highlight focus with 2 px ring and 2 px offset. Chips support keyboard removal. | Error icon plus text linked to field. Keep invalid input editable. Show checking separately from valid. |
| Queue row | Entire case link selects. Hover shows underline. Selected row uses tinted fill, left rule and current-state semantics. | Pending selection clears old detail immediately. Stale rows show observation time. No reordering beneath a focused action. |
| Chat bubble | Incoming left, customer response right. Explicit actor, language where needed and local time. Show textual send state. | Failed send stays distinct from failed TMS write. Never offer transport retry from an optimistic bubble. |
| Status and timeline | Pair a verb and object, such as “Address verified”. Use icon, text and time. Timeline is an ordered list. | Uncertain uses an open circle and “Checking update”. Rejected uses alert and reason. Opt-out uses muted bell-off plus “Contact stopped”. |
| Dialog and sheet | Name the shipment and action. Focus the heading or safe choice, trap focus, Escape cancels before submission and restore focus to trigger. | Invalidate on selection, owner or revision change. Closing cannot cancel dispatched work. Never place automatic focus on a destructive button. |
| Graph and metric | Show unit, timeframe, numerator, denominator and accessible definition. Direct labels, differentiated line patterns and a table equivalent. | Missing periods leave gaps. No fabricated sparkline, progress ring or animated count. |
| Feedback | Inline banner for persistent issues. Noncritical receipt may use a polite live region. | No auto-dismiss for delivery uncertainty, outage, lost ownership or opt-out. Use a single assertive announcement for urgent blocking errors. |

Use 120 ms color transitions and 160 ms sheet transitions. Respect reduced motion by removing movement, shimmer and smooth scrolling. Keep keyboard focus visible above sticky controls. A new message scrolls into view only when already at the end. Otherwise show a keyboard-accessible “New messages” link. Avoid repeating the transcript on refresh.

## Voice and content

Operators see concise evidence and next steps. Customers see one question at a time in their chosen language. Prefer “We’re checking whether your new slot was saved. You don’t need to send it again.” Avoid technical codes in chat. Never imply that a scheduled attempt means a delivered parcel or that a prepaid mode change means money was received. No promise of refunds, discounts or free delivery. Review translated safety copy with fluent speakers before launch.
