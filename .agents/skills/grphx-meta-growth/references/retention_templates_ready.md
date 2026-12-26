# GRPHX — Copy-Paste WhatsApp & Shopify Email Retention Templates

Written strictly in **GRPHX's international luxury streetwear tone** (calm, editorial, zero loud discount spam). Paste directly into **Shopify Email / Klaviyo** and **WhatsApp Business (Interakt / BiteSpeed / Wati)**.

---

## 1. WhatsApp Flow 1 — COD Confirmation & Prepaid Upgrade (Highest ROI in India)
**Trigger:** Order Placed (`payment_gateway == COD`) · **Delay:** 2 minutes

```text
GRPHX — ORDER CONFIRMATION (#{{order_number}})

Thank you for your order from AW27 — The Reset.

Item: {{line_item_title}} ({{variant_title}})
Total: ₹{{order_total}} (Cash on Delivery)

Please confirm your Cash on Delivery dispatch below so our studio can prioritize packing:

[ Confirm COD Order ]
[ Switch to Prepaid — Priority Dispatch ]

Unsure about sizing before we pack? Reply with your height & weight and our studio team will verify your fit before dispatch.
```

---

## 2. WhatsApp Flow 2 — Abandoned Checkout Concierge
**Trigger:** Checkout Abandoned · **Delay:** 4 hours

```text
GRPHX — RESERVED IN YOUR BAG

Hi {{first_name}},

Your {{line_item_title}} is still held in your GRPHX bag:
{{abandoned_checkout_url}}

If you have any question on sizing, fabric weight, or delivery time to your city, simply reply here — our team will help directly.
```

---

## 3. Shopify Email — Abandoned Checkout (Touch 1: 30 Minutes)
- **Subject:** `Reserved in your bag — GRPHX`
- **Preview Text:** `AW27 — The Reset. Complete your order or reply for a quick fit check.`
- **Body:**
  > **RESERVED IN YOUR BAG**
  >
  > You left **{{line_item_title}}** in your checkout.
  >
  > Every GRPHX piece is produced in small batches with heavyweight fabrics, precision hardware, and architectural fits.
  >
  > **Not sure between two sizes?** Reply directly to this email with your height & weight and we'll confirm the exact size before dispatch.
  >
  > **[ RETURN TO CHECKOUT ]**
  >
  > *Priority prepaid dispatch across India · Clean exchange support · www.grphx.in*

---

## 4. Shopify Email — Luxury Welcome Series (3 Touches, Zero Coupon Clutter)

### Welcome Email 1 (Immediate)
- **Subject:** `Welcome to GRPHX — AW27 / The Reset`
- **Preview Text:** `Form. Weight. Detail. Architectural streetwear engineered in India.`
- **Body:**
  > **GRPHX — AW27 / THE RESET**
  >
  > Welcome inside.
  >
  > GRPHX is built around a single rule: remove excess noise, elevate silhouette, weight, and hardware. No oversized graphics. No seasonal clutter. Just sculptural proportions engineered to stand anywhere in the world.
  >
  > As a member of our private list, you receive **24-hour early access** before every new drop and restock.
  >
  > **[ EXPLORE AW27 — THE RESET ]**

### Welcome Email 2 (Day 3)
- **Subject:** `Study in Silhouette & Weight`
- **Preview Text:** `Inside three signature pieces from AW27.`
- **Body:**
  > **THREE ARCHITECTURAL SIGNATURES**
  >
  > 01 / **Sculptural Barrel Jeans** — Heavyweight washed charcoal-black denim with curved crescent seam paneling and unisex wide volume.
  > 02 / **4-Pocket Utility Shirt** — Oversized drop-shoulder matte weave with four 3D bellows flap pockets and brushed silver ring snaps.
  > 03 / **Cropped Bomber Shrug** — Matte technical bolero silhouette with left-bicep cargo zip and right-forearm utility pocket.
  >
  > **[ VIEW THE COLLECTION ]**

### Welcome Email 3 (Day 7)
- **Subject:** `Built to Layer — Complete Looks`
- **Preview Text:** `How KAI & NYRA style AW27 silhouettes.`
- **Body:**
  > **MODULAR SILHOUETTES**
  >
  > Every piece in AW27 is engineered to proportion seamlessly with the rest of the line — from the Asymmetric Zip Tank under the 4-Pocket Utility Shirt, to the Front-Zip Racerback Bra layered beneath the Cropped Bomber Shrug and Double-Waist Stripe Cutout Jeans.
  >
  > **[ SHOP COMPLETE LOOKS ]**

---

## 5. Post-Purchase WhatsApp Care + Day-18 Email Cross-Sell

### Delivery Day (WhatsApp)
```text
GRPHX — DELIVERED (#{{order_number}})

Your AW27 piece has arrived.

Garment Care:
• Cold gentle wash inside-out
• Line dry in shade
• Avoid direct high heat on metallic hardware & contrast panels

Need a size swap or styling advice? Reply directly to this message.
```

### Day 18 Email — "Complete Your Rotation"
- **Subject:** `Built to pair with your GRPHX piece`
- **Body:** Showcase 3 complementary `Style With` items (with clean 3:4 studio imagery) + zero-discount authority CTA `COMPLETE THE LOOK`.
