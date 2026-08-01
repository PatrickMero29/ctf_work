cipher = "🌳🌲🌴🌵🎄🌿☘️🍀🍃🌴🍂🌵🍁🪴🌴🌵🌱🌴☘️🍂🌴🌾🌵🌳🌲🌴🌵🎋🎍🪴🌱🍂🌵🍁🪴🌴🌵🍂🎍☘️🍀🎍☘️🍀🪵🌵🌳🌲🌴🌵🍂🍃🌴🌴🪨🍃🌴🍂🍂🌵☘️🎍🍀🌲🌳🍂🌵🪴⛰️🍁🪴🌾🍁☘️🌱🌵🌳🌲🌴🌵🍃⛰️🪴🎍🏕️🌴🌴🌳🍂🌵🍂🎍☘️🍀🪵🌵🎋🌿🍂🌲🎋🍁🍂🌲🌺🍂⛰️🌻🌼🍁☘️🌸🌻🌳🪴🌴🌴🍂🌻🍁☘️🌱🌻🏕️🍁☘️🍀🍁🪴⛰️⛰️🍂🪻🌵🎍☘️🌵🌳🌲🌴🌵🍃🍁☘️🌱🌱⛰️🦌☘️🌵🌿☘️🌱🌴🪴🪵🌵🎄🌿🍂🌳🌵🌱⛰️☘️🦘🌳🌵🍀🌴🌳🌵🎋🎍🌳🌳🌴☘️🌵🎋🌸🌵🍁🌵🍂🪨🎍🌱🌴🪴🪵"

# Clean invisible variation selectors that break character counting
cipher = cipher.replace("\ufe0f", "")

unique = []
for c in cipher:
    if c not in unique:
        unique.append(c)

print(f"Total unique characters: {len(unique)}")

alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
mapping = {}
letter_idx = 0

for c in unique:
    if c == "🌵":
        mapping[c] = " "
    else:
        mapping[c] = alphabet[letter_idx]
        letter_idx += 1

translated = "".join(mapping[c] for c in cipher)
print("\nTranslated String:")
print(translated)