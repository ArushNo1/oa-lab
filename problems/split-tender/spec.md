# Split Tender

## Signature

```cpp
vector<string> processEvents(vector<string> events);
```

## Statement

You process gift-card events in order and return one result string per event.

Each event is a space-separated string.

- `ADD_GIFTCARD <card_id> <amount>`
  - `amount` is an integer.
  - If `amount <= 0`, or `card_id` already exists, return `INVALID` and leave state unchanged.
  - Otherwise append the card with that balance and return `OK`.
- `CHARGE <amount>`
  - If `amount <= 0`, return `INVALID` and leave state unchanged.
  - If the sum of remaining balances is `< amount`, return `DECLINED` and leave every balance unchanged.
  - Otherwise drain cards in insertion order, skipping cards whose balance is already 0. Return the splits as `id:charged` joined by commas, in the order cards were used. Example: `a:10,b:15`.

Unknown operations return `INVALID`.

## Examples

### Example 1
Input:
["ADD_GIFTCARD a 50", "ADD_GIFTCARD b 30", "CHARGE 40", "CHARGE 25"]

Output:
["OK", "OK", "a:40", "a:10,b:15"]

### Example 2
Input:
["ADD_GIFTCARD a 10", "CHARGE 11"]

Output:
["OK", "DECLINED"]

## Constraints

- 1 <= events.length <= 10000
- 1 <= card_id.length <= 32
- amounts fit in a signed 32-bit integer
- card ids contain no spaces

## Notes

- Edit `solution.cpp` only. Do not add `main()`.
- Public examples live in `fixtures.json`. Extra edge cases live in `hidden_tests.json`.
