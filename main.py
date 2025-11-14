from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from pydantic import BaseModel
from typing import Dict, List
import httpx
import uvicorn

app = FastAPI()

# ---------- Static files for images ----------
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ---------- ESP8266 / ESP32 config ----------
# CHANGE this to the IP of your ESP (printed in Serial Monitor)
ESP_BASE_URL = "http://192.168.0.50"   # <-- change IP
ESP_ENDPOINT = "/make-drink"           # <-- must match ESP route


# ---------- Pydantic model for items from frontend ----------
class OrderItem(BaseModel):
    drinkId: str
    drinkName: str
    quantity: int
    calories: int
    ratios: Dict[str, int]


# ---------- Frontend page ----------
@app.get("/", response_class=HTMLResponse)
async def builder():
    return HTMLResponse("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8" />
    <title>Signature Mocktail Builder</title>
    <style>
        * { box-sizing: border-box; }
        body {
            margin: 0;
            padding: 0;
            font-family: "Playfair Display", serif;
            background-color: #d0a14b; /* golden menu background */
            color: #1f130d;
        }
        .page {
            max-width: 1100px;
            margin: 0 auto;
            padding: 40px 20px 60px;
        }
        h1 {
            font-size: 40px;
            letter-spacing: 2px;
            text-align: center;
            margin-bottom: 4px;
        }
        .subtitle {
            text-align: center;
            font-size: 16px;
            margin-bottom: 16px;
        }
        .image-wrapper {
            width: 100%;
            max-width: 900px;
            margin: 10px auto 24px;
            border-radius: 22px;
            overflow: hidden;
            box-shadow: 0 6px 12px rgba(0,0,0,0.3);
            background: #000;
        }
        #drinkImage {
            width: 100%;
            height: 280px;
            object-fit: cover;
            display: block;
        }
        .builder-card {
            background: #fdfaf4;
            border-radius: 18px;
            padding: 22px 26px 26px;
            box-shadow: 0 6px 12px rgba(0,0,0,0.2);
        }
        .row {
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
            margin-bottom: 12px;
        }
        .col {
            flex: 1;
            min-width: 200px;
        }
        label {
            font-weight: 600;
            font-size: 18px;
        }
        select, input[type="number"] {
            margin-top: 4px;
            padding: 4px 8px;
            font-size: 15px;
            width: 100%;
            border-radius: 6px;
            border: 1px solid #b1844a;
            background: #fff7ea;
        }
        .calories-note {
            margin-top: 6px;
            font-size: 13px;
        }
        .slider-block {
            margin-top: 10px;
            margin-bottom: 10px;
        }
        .slider-label-main {
            font-weight: 700;
            font-size: 17px;
            margin-bottom: 4px;
        }
        .slider-value {
            font-size: 13px;
            margin-top: 2px;
        }
        input[type="range"] {
            width: 100%;
        }
        .total-line {
            margin-top: 8px;
            font-size: 14px;
            font-weight: 600;
        }
        .total-error {
            color: #b22222;
        }
        .btn-row {
            margin-top: 16px;
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
        }
        button {
            border-radius: 20px;
            border: 1px solid #1f130d;
            background: #1f130d;
            color: #fdf5e6;
            padding: 8px 16px;
            font-size: 14px;
            cursor: pointer;
        }
        button.secondary {
            background: transparent;
            color: #1f130d;
        }
        button:hover {
            opacity: 0.9;
        }
        .summary-card {
            margin-top: 22px;
            background: #f8eddc;
            border-radius: 14px;
            padding: 16px 20px;
            font-size: 14px;
        }
        .summary-title {
            font-weight: 700;
            margin-bottom: 6px;
        }
        .summary-empty {
            font-style: italic;
            color: #5c4935;
        }
        .summary-item {
            margin-bottom: 8px;
        }
        .summary-item:last-child {
            margin-bottom: 0;
        }
    </style>
</head>
<body>
<div class="page">
    <h1>SIGNATURE MOCKTAIL</h1>
    <div class="subtitle">
        Customize your drink (100 mL) — set the ratio of Orange Juice, Water, Coca-Cola, Sprite, Ginger Ale, and Red Bull.
    </div>

    <div class="image-wrapper">
        <!-- default image will be changed by JS -->
        <img id="drinkImage" src="/static/amber_storm.jpg" alt="Drink image" />
    </div>

    <div class="builder-card">
        <div class="row">
            <div class="col">
                <label for="drinkSelect">Drink</label>
                <select id="drinkSelect"></select>
                <div id="caloriesNote" class="calories-note"></div>
            </div>
            <div class="col">
                <label for="quantityInput">Quantity</label>
                <input id="quantityInput" type="number" min="1" value="1" />
            </div>
        </div>

        <div id="slidersContainer"></div>
        <div id="totalLine" class="total-line"></div>

        <div class="btn-row">
            <button id="addDrinkBtn">+ Add Drink</button>
            <button id="viewSummaryBtn" class="secondary">View Order Summary</button>
            <button id="clearBtn" class="secondary">Clear Order</button>
            <button id="checkoutBtn">Checkout</button>
        </div>
    </div>

    <div id="summaryCard" class="summary-card">
        <div class="summary-title">Order Summary</div>
        <div id="summaryContent" class="summary-empty">
            No drinks added yet. Build your cart to see the summary here.
        </div>
    </div>
</div>

<script>
// ========= Base ingredients (for reference) =========
const INGREDIENTS = [
    "Orange Juice",
    "Water",
    "Coca-Cola",
    "Sprite",
    "Ginger Ale",
    "Red Bull"
];

// ========= All drinks from your menu =========
const DRINKS = [
    // DEFAULT FIRST DRINK
    {
        id: "amber_storm",
        name: "Amber Storm",
        calories: 104,
        ingredients: ["Orange Juice", "Coca-Cola", "Ginger Ale"]
    },

    // Carbonated Classic
    {
        id: "classic_fusion",
        name: "Classic Fusion",
        calories: 76,
        ingredients: ["Coca-Cola", "Ginger Ale"]
    },
    {
        id: "chaos_punch",
        name: "Chaos Punch",
        calories: 204,
        ingredients: ["Orange Juice", "Water", "Coca-Cola", "Sprite", "Ginger Ale", "Red Bull"]
    },
    {
        id: "crystal_chill",
        name: "Crystal Chill",
        calories: 56,
        ingredients: ["Sprite", "Water", "Ginger Ale"]
    },
    {
        id: "cola_spark",
        name: "Cola Spark",
        calories: 81,
        ingredients: ["Coca-Cola", "Sprite"]
    },
    {
        id: "dark_amber",
        name: "Dark Amber",
        calories: 65,
        ingredients: ["Coca-Cola", "Ginger Ale"]
    },
    {
        id: "voltage_fizz",
        name: "Voltage Fizz",
        calories: 117,
        ingredients: ["Red Bull", "Sprite", "Ginger Ale"]
    },

    // Fruit Drinks
    {
        id: "citrus_cloud",
        name: "Citrus Cloud",
        calories: 84,
        ingredients: ["Orange Juice", "Sprite", "Water"]
    },
    {
        id: "golden_breeze",
        name: "Golden Breeze",
        calories: 64,
        ingredients: ["Ginger Ale", "Orange Juice", "Sprite"]
    },
    {
        id: "sparkling_citrus_mix",
        name: "Sparkling Citrus Mix",
        calories: 118,
        ingredients: ["Sprite", "Orange Juice", "Ginger Ale"]
    },
    {
        id: "citrus_shine",
        name: "Citrus Shine",
        calories: 71,
        ingredients: ["Orange Juice", "Sprite"]
    },
    {
        id: "energy_sunrise",
        name: "Energy Sunrise",
        calories: 67,
        ingredients: ["Red Bull", "Orange Juice", "Water"]
    },
    {
        id: "sunset_fizz",
        name: "Sunset Fizz",
        calories: 87,
        ingredients: ["Red Bull", "Sprite", "Orange Juice"]
    },
    {
        id: "tropical_charge",
        name: "Tropical Charge",
        calories: 86,
        ingredients: ["Red Bull", "Sprite", "Orange Juice"]
    },

    // ---- Single-Ingredient Base Drinks (NEW) ----
    {
        id: "base_orange_juice",
        name: "Orange Juice",
        calories: 45,
        ingredients: ["Orange Juice"]
    },
    {
        id: "base_water",
        name: "Water",
        calories: 0,
        ingredients: ["Water"]
    },
    {
        id: "base_coca_cola",
        name: "Coca-Cola",
        calories: 140,
        ingredients: ["Coca-Cola"]
    },
    {
        id: "base_sprite",
        name: "Sprite",
        calories: 140,
        ingredients: ["Sprite"]
    },
    {
        id: "base_ginger_ale",
        name: "Ginger Ale",
        calories: 120,
        ingredients: ["Ginger Ale"]
    },
    {
        id: "base_red_bull",
        name: "Red Bull",
        calories: 110,
        ingredients: ["Red Bull"]
    }
];

// ========= Image mapping (id -> /static file) =========
const DRINK_IMAGES = {
    "classic_fusion": "/static/classic_fusion.jpg",
    "chaos_punch": "/static/chaos_punch.jpg",
    "crystal_chill": "/static/crystal_chill.jpg",
    "cola_spark": "/static/cola_spark.jpg",
    "dark_amber": "/static/dark_amber.jpg",
    "voltage_fizz": "/static/voltage_fizz.jpg",
    "amber_storm": "/static/amber_storm.jpg",
    "citrus_cloud": "/static/citrus_cloud.jpg",
    "golden_breeze": "/static/golden_breeze.jpg",
    "sparkling_citrus_mix": "/static/sparkling_citrus_mix.jpg",
    "citrus_shine": "/static/citrus_shine.jpg",
    "energy_sunrise": "/static/energy_sunrise.jpg",
    "sunset_fizz": "/static/sunset_fizz.jpg",
    "tropical_charge": "/static/tropical_charge.jpg"
};

let cart = [];

// ---- localStorage support so summary survives refresh ----
const CART_STORAGE_KEY = "mocktail_cart_v1";

function saveCart() {
    try {
        localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
    } catch (e) {
        console.warn("Could not save cart:", e);
    }
}

function loadCart() {
    try {
        const raw = localStorage.getItem(CART_STORAGE_KEY);
        if (raw) {
            cart = JSON.parse(raw);
        } else {
            cart = [];
        }
    } catch (e) {
        console.warn("Could not load cart:", e);
        cart = [];
    }
    renderSummary();
}

// DOM refs
const drinkSelect = document.getElementById("drinkSelect");
const caloriesNote = document.getElementById("caloriesNote");
const slidersContainer = document.getElementById("slidersContainer");
const totalLine = document.getElementById("totalLine");
const quantityInput = document.getElementById("quantityInput");
const addDrinkBtn = document.getElementById("addDrinkBtn");
const viewSummaryBtn = document.getElementById("viewSummaryBtn");
const clearBtn = document.getElementById("clearBtn");
const checkoutBtn = document.getElementById("checkoutBtn");
const summaryContent = document.getElementById("summaryContent");

// ---- Helper functions ----
function populateDrinkSelect() {
    DRINKS.forEach((d, index) => {
        const opt = document.createElement("option");
        opt.value = d.id;
        opt.textContent = d.name;
        if (index === 0) opt.selected = true;
        drinkSelect.appendChild(opt);
    });
}

function getSelectedDrink() {
    const id = drinkSelect.value;
    return DRINKS.find(d => d.id === id);
}

function renderSlidersForDrink(drink) {
    slidersContainer.innerHTML = "";
    const ingredients = drink.ingredients;

    ingredients.forEach((ing) => {
        const defaultVal = Math.round(100 / ingredients.length);

        const block = document.createElement("div");
        block.className = "slider-block";

        const title = document.createElement("div");
        title.className = "slider-label-main";
        title.textContent = ing + " %";
        block.appendChild(title);

        const slider = document.createElement("input");
        slider.type = "range";
        slider.min = "0";
        slider.max = "100";
        slider.value = defaultVal.toString();
        slider.dataset.ingredient = ing;
        block.appendChild(slider);

        const valueLabel = document.createElement("div");
        valueLabel.className = "slider-value";
        valueLabel.textContent = ing + ": " + defaultVal + "%";
        block.appendChild(valueLabel);

        slider.addEventListener("input", () => {
            valueLabel.textContent = ing + ": " + slider.value + "%";
            updateTotal();
        });

        slidersContainer.appendChild(block);
    });

    updateTotal();
}

function getCurrentRatios() {
    const sliders = slidersContainer.querySelectorAll("input[type='range']");
    const ratios = {};
    sliders.forEach(slider => {
        const ing = slider.dataset.ingredient;
        ratios[ing] = Number(slider.value);
    });
    return ratios;
}

function updateTotal() {
    const ratios = getCurrentRatios();
    let total = 0;
    Object.values(ratios).forEach(v => total += v);
    totalLine.textContent = "Total: " + total + "%";
    if (total !== 100) {
        totalLine.classList.add("total-error");
        totalLine.textContent += " (please adjust to 100%)";
    } else {
        totalLine.classList.remove("total-error");
    }
    return total;
}

function renderSummary() {
    if (cart.length === 0) {
        summaryContent.className = "summary-empty";
        summaryContent.textContent = "No drinks added yet. Build your cart to see the summary here.";
        return;
    }
    summaryContent.className = "";
    summaryContent.innerHTML = "";
    cart.forEach((item, idx) => {
        const div = document.createElement("div");
        div.className = "summary-item";

        const parts = [];
        for (const [ing, val] of Object.entries(item.ratios)) {
            if (val > 0) {
                parts.push(ing + " " + val + "%");
            }
        }

        div.innerHTML = `
            <strong>${idx + 1}. ${item.drinkName}</strong> &times; ${item.quantity}<br/>
            <span>${parts.join(", ")}</span><br/>
            <span>${item.calories} calories each (ratio does not change calories)</span>
        `;
        summaryContent.appendChild(div);
    });
}

function updateDrinkImage(drinkId) {
    const img = document.getElementById("drinkImage");
    const src = DRINK_IMAGES[drinkId] || "/static/amber_storm.jpg";
    img.src = src;
    img.alt = drinkId;
}

// ---- Button handlers ----
addDrinkBtn.addEventListener("click", () => {
    const drink = getSelectedDrink();
    const qty = Math.max(1, Number(quantityInput.value) || 1);
    const total = updateTotal();
    if (total !== 100) {
        alert("Please make sure the total percentage is exactly 100% before adding the drink.");
        return;
    }
    const ratios = getCurrentRatios();
    cart.push({
        drinkId: drink.id,
        drinkName: drink.name,
        quantity: qty,
        calories: drink.calories,
        ratios: ratios
    });
    saveCart();  // persist
    alert("Added " + qty + " × " + drink.name + " to your cart.");
    renderSummary();
});

viewSummaryBtn.addEventListener("click", () => {
    renderSummary();
    document.getElementById("summaryCard").scrollIntoView({ behavior: "smooth" });
});

clearBtn.addEventListener("click", () => {
    if (!confirm("Clear the entire order?")) return;
    cart = [];
    saveCart();
    renderSummary();
});

checkoutBtn.addEventListener("click", async () => {
    if (cart.length === 0) {
        alert("Your cart is empty.");
        return;
    }
    try {
        const response = await fetch("/checkout", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(cart)
        });
        if (!response.ok) {
            throw new Error("Server error " + response.status);
        }
        const data = await response.json();
        alert(data.message || "Checkout sent to machine!");
        cart = [];
        saveCart();
        renderSummary();
    } catch (err) {
        alert("Failed to send order to machine: " + err.message);
    }
});

// ---- Drink select change ----
drinkSelect.addEventListener("change", () => {
    const d = getSelectedDrink();
    caloriesNote.textContent = d.calories + " calories • Price fixed regardless of ratio.";
    renderSlidersForDrink(d);
    updateDrinkImage(d.id);
});

// ---- Init page ----
populateDrinkSelect();
const initialDrink = getSelectedDrink();
caloriesNote.textContent = initialDrink.calories + " calories • Price fixed regardless of ratio.";
renderSlidersForDrink(initialDrink);
updateDrinkImage(initialDrink.id);
loadCart();  // restore summary from previous session
</script>
</body>
</html>
    """)


# ---------- Checkout endpoint: send orders to ESP ----------
@app.post("/checkout")
async def checkout(items: List[OrderItem]):
    async with httpx.AsyncClient() as client:
        for item in items:
            payload = {
                "drinkName": item.drinkName,
                "quantity": item.quantity,
                "ratios": item.ratios
            }
            await client.post(
                ESP_BASE_URL + ESP_ENDPOINT,
                json=payload,
                timeout=60.0
            )
    return {"status": "ok", "message": "Order sent to smart bartender!"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
