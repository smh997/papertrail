from app.memory import remember, recall

remember("mohammad",   ["Prefers aisle seats", "Aeroplan tier is Gold", "Flies Toronto to London"])
remember("other_user", ["Prefers window seats", "Aeroplan tier is Silver"])

print("recall  :", recall("mohammad", "what seat do I like?", k=2))
print("tier    :", recall("mohammad", "what is my loyalty tier?", k=2))
print("ISOLATION:", recall("other_user", "what is my tier?", k=2))