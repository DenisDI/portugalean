/-
The formal model: what an instrument is, what it means for a provision to exist,
and why the checks that Lean runs on the generated data prove what they claim.

Nothing in this file knows any Portuguese law. The generated files under
`PtLaw/Data` instantiate it with the provisions of each instrument, and Lean's
kernel evaluates the checks (`by decide +kernel`). The theorems below turn the
outcome of a check, a `Bool` or a list, into a statement quantified over every
provision of the instrument.

Core Lean only: no Mathlib, no `native_decide`, no `sorry`, no axioms beyond the
three that `decide` itself relies on (see `Audit.lean`).
-/

namespace PtLaw

/-- Each key component fits below this bound, including four-letter alíneas in base 27. -/
def M : Nat := 1000000

/-- Exclusive upper bound of every `Key.code`. -/
def bound : Nat := M * M * M * M * M * M * M

/--
Where a provision sits inside one instrument. `0` means "this level is absent".

* `body`  numbering body: `0` is the diploma's own articles, `1`.. are annexed codes
* `art`   article number; `sfx` its suffix (`-A` = 1, `-B` = 2, ...)
* `num`   número; `al` alínea (a = 1, b = 2, ...); `sub` subalínea or numbered item
* `dup`   occurrence index when the source text repeats a designation (normally 0)
-/
structure Key where
  body : Nat
  art : Nat
  sfx : Nat
  num : Nat
  al : Nat
  sub : Nat
  dup : Nat
  deriving DecidableEq, Repr

namespace Key

/-- All components within bounds. -/
def ok (k : Key) : Bool :=
  decide (k.body < M) && decide (k.art < M) && decide (k.sfx < M) && decide (k.num < M) &&
    decide (k.al < M) && decide (k.sub < M) && decide (k.dup < M)

/-- A key as one number, most significant component first. Computed here, never
supplied by the generator. -/
def code (k : Key) : Nat :=
  (((((k.body * M + k.art) * M + k.sfx) * M + k.num) * M + k.al) * M + k.sub) * M + k.dup

/-- An article: nothing below the article level is set. -/
def isArticle (k : Key) : Bool :=
  decide (k.num = 0) && decide (k.al = 0) && decide (k.sub = 0) && decide (k.dup = 0)

/-- The approving decree, its annexes and article suffixes have distinct scopes. -/
abbrev SameArticle (a b : Key) : Prop :=
  a.body = b.body ∧ a.art = b.art ∧ a.sfx = b.sfx

/-- The provision that contains this one: the lowest level that is set is cleared. -/
def parent (k : Key) : Key :=
  if k.dup ≠ 0 then { k with dup := 0 }
  else if k.sub ≠ 0 then { k with sub := 0 }
  else if k.al ≠ 0 then { k with al := 0 }
  else { k with num := 0 }

theorem ok_iff (k : Key) :
    k.ok = true ↔ k.body < M ∧ k.art < M ∧ k.sfx < M ∧ k.num < M ∧ k.al < M ∧ k.sub < M ∧ k.dup < M := by
  simp [ok, and_assoc]

/-- Within bounds, different keys have different codes. -/
theorem code_inj {a b : Key} (ha : a.ok = true) (hb : b.ok = true) (h : a.code = b.code) : a = b := by
  obtain ⟨b1, a1, s1, n1, l1, u1, d1⟩ := a
  obtain ⟨b2, a2, s2, n2, l2, u2, d2⟩ := b
  simp only [ok_iff, M] at ha hb
  simp only [code, M] at h
  have : b1 = b2 ∧ a1 = a2 ∧ s1 = s2 ∧ n1 = n2 ∧ l1 = l2 ∧ u1 = u2 ∧ d1 = d2 := by omega
  obtain ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩ := this
  rfl

end Key

/-- Whether DRE marks the provision as in force, repealed or suspended. -/
inductive Status where
  | live
  | revoked
  | suspended
  deriving DecidableEq, Repr

/-- One provision. `since` is the date (yyyymmdd) of the version DRE serves. -/
structure Node where
  key : Key
  status : Status
  since : Nat
  deriving Repr

/-- The provisions of one instrument, as a binary tree. -/
inductive T where
  | leaf : T
  | node : T → Node → T → T

namespace T

/-- Every provision of the instrument. -/
def toList : T → List Node
  | leaf => []
  | node l x r => l.toList ++ x :: r.toList

/-- The tree is a search tree on `Key.code` with every code in `[lo, hi)`, and
every key is within bounds. Checked by evaluation; the generator is not trusted
to have built the tree correctly. -/
def wf : T → Nat → Nat → Bool
  | leaf, _, _ => true
  | node l x r, lo, hi =>
    x.key.ok && decide (lo ≤ x.key.code) && decide (x.key.code < hi) &&
      l.wf lo x.key.code && r.wf (x.key.code + 1) hi

/-- Search by code. -/
def find? : T → Nat → Option Node
  | leaf, _ => none
  | node l x r, c =>
    if c = x.key.code then some x else if c < x.key.code then l.find? c else r.find? c

theorem wf_bounds {t : T} {lo hi : Nat} (h : t.wf lo hi = true) :
    ∀ n ∈ t.toList, lo ≤ n.key.code ∧ n.key.code < hi ∧ n.key.ok = true := by
  induction t generalizing lo hi with
  | leaf => intro n hn; simp [toList] at hn
  | node l x r ihl ihr =>
    simp only [wf, Bool.and_eq_true, decide_eq_true_eq] at h
    obtain ⟨⟨⟨⟨hok, hlo⟩, hhi⟩, hl⟩, hr⟩ := h
    intro n hn
    simp only [toList, List.mem_append, List.mem_cons] at hn
    rcases hn with hn | rfl | hn
    · have := ihl hl n hn
      exact ⟨this.1, by omega, this.2.2⟩
    · exact ⟨hlo, hhi, hok⟩
    · have := ihr hr n hn
      exact ⟨by omega, this.2.1, this.2.2⟩

/-- What `find?` returns is a provision of the instrument, with the code asked for. -/
theorem find?_some {t : T} {c : Nat} {n : Node} (h : t.find? c = some n) :
    n ∈ t.toList ∧ n.key.code = c := by
  induction t with
  | leaf => simp [find?] at h
  | node l x r ihl ihr =>
    simp only [find?] at h
    simp only [toList, List.mem_append, List.mem_cons]
    split at h
    · next heq =>
      cases h
      exact ⟨Or.inr (Or.inl rfl), heq.symm⟩
    · split at h
      · have := ihl h
        exact ⟨Or.inl this.1, this.2⟩
      · have := ihr h
        exact ⟨Or.inr (Or.inr this.1), this.2⟩

/-- Every stored provision is found by its code in a well-formed tree. -/
theorem find?_of_mem {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) {n : Node}
    (hn : n ∈ t.toList) : t.find? n.key.code = some n := by
  induction t generalizing lo hi with
  | leaf => simp [toList] at hn
  | node l x r ihl ihr =>
    simp only [wf, Bool.and_eq_true, decide_eq_true_eq] at hwf
    obtain ⟨⟨⟨⟨_, _⟩, _⟩, hl⟩, hr⟩ := hwf
    simp only [toList, List.mem_append, List.mem_cons] at hn
    rcases hn with hn | rfl | hn
    · have hlt := (wf_bounds hl n hn).2.1
      simpa only [find?, ite_eq_right (Nat.ne_of_lt hlt), ite_eq_left hlt] using ihl hl hn
    · simp [find?]
    · have hge := (wf_bounds hr n hn).1
      have hne : n.key.code ≠ x.key.code := by omega
      have hnlt : ¬ n.key.code < x.key.code := by omega
      simpa only [find?, ite_eq_right hne, ite_eq_right hnlt] using ihr hr hn

/-- In a well-formed tree, when `find?` returns nothing there is nothing to find. -/
theorem find?_none {t : T} {lo hi c : Nat} (hwf : t.wf lo hi = true) (h : t.find? c = none) :
    ∀ n ∈ t.toList, n.key.code ≠ c := by
  intro n hn heq
  rw [← heq, find?_of_mem hwf hn] at h
  cases h

/-- Codes strictly increase along the tree: no two provisions share a code. -/
theorem wf_sorted {t : T} {lo hi : Nat} (h : t.wf lo hi = true) :
    t.toList.Pairwise (fun a b => a.key.code < b.key.code) := by
  induction t generalizing lo hi with
  | leaf => simp [toList]
  | node l x r ihl ihr =>
    have h' := h
    simp only [wf, Bool.and_eq_true, decide_eq_true_eq] at h'
    obtain ⟨⟨⟨⟨_, _⟩, _⟩, hl⟩, hr⟩ := h'
    simp only [toList]
    rw [List.pairwise_append]
    refine ⟨ihl hl, ?_, ?_⟩
    · rw [List.pairwise_cons]
      refine ⟨fun b hb => ?_, ihr hr⟩
      have := (wf_bounds hr b hb).1
      omega
    · intro a ha b hb
      have ha' := (wf_bounds hl a ha).2.1
      rcases List.mem_cons.mp hb with rfl | hb
      · exact ha'
      · have := (wf_bounds hr b hb).1
        omega

/-- **Identifier uniqueness.** No two provisions of a well-formed instrument have
the same key. -/
theorem keys_unique {t : T} {lo hi : Nat} (h : t.wf lo hi = true) :
    t.toList.Pairwise (fun a b => a.key ≠ b.key) :=
  (wf_sorted h).imp (fun {a b} hlt heq => by rw [heq] at hlt; exact Nat.lt_irrefl _ hlt)

/-- The status of the provision with key `k`, if the instrument has one. -/
def statusOf? (t : T) (k : Key) : Option Status :=
  if k.ok then (t.find? k.code).map (·.status) else none

/-- **Existence.** A status answer names a provision of the instrument with exactly
that key. -/
theorem exists_of_statusOf? {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) {k : Key} {s : Status}
    (h : t.statusOf? k = some s) : ∃ n ∈ t.toList, n.key = k ∧ n.status = s := by
  unfold statusOf? at h
  split at h
  · next hk =>
    cases hf : t.find? k.code with
    | none => simp [hf] at h
    | some n =>
      simp only [hf, Option.map_some, Option.some.injEq] at h
      obtain ⟨hmem, hcode⟩ := find?_some hf
      exact ⟨n, hmem, Key.code_inj (wf_bounds hwf n hmem).2.2 hk hcode, h⟩
  · cases h

/-- A status answer is exact in both directions: lookup returns the status of
every stored provision, and only of a provision with the requested key. -/
theorem statusOf?_eq_some_iff {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true)
    {k : Key} {s : Status} :
    t.statusOf? k = some s ↔ ∃ n ∈ t.toList, n.key = k ∧ n.status = s := by
  constructor
  · exact exists_of_statusOf? hwf
  · rintro ⟨n, hn, rfl, rfl⟩
    simp only [statusOf?, (wf_bounds hwf n hn).2.2, ↓reduceIte,
      find?_of_mem hwf hn, Option.map_some]

/-- **Non-existence.** No answer for a key within bounds means that no provision of
the instrument has that key. This is a statement about the whole instrument, not
about one position in a data structure. -/
theorem absent_of_statusOf? {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) {k : Key}
    (hk : k.ok = true) (h : t.statusOf? k = none) : ∀ n ∈ t.toList, n.key ≠ k := by
  unfold statusOf? at h
  simp only [hk, ↓reduceIte] at h
  cases hf : t.find? k.code with
  | some n => simp [hf] at h
  | none =>
    intro n hn heq
    exact find?_none hwf hf n hn (by rw [heq])

/-- The citing provision exists inside a número, and no provision in the same
article belongs to an earlier número. Zero denotes the absence of this level. -/
def NoPreviousNumero (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧ 0 < src.num ∧
  ¬ ∃ p ∈ t.toList, p.key.body = src.body ∧ p.key.art = src.art ∧ p.key.sfx = src.sfx ∧
    0 < p.key.num ∧ p.key.num < src.num

theorem no_previous_numero_of_first {t : T} {src : Key}
    (hsrc : ∃ n ∈ t.toList, n.key = src) (hfirst : src.num = 1) :
    t.NoPreviousNumero src := by
  refine ⟨hsrc, by omega, ?_⟩
  rintro ⟨p, _, _, _, _, hpos, hlt⟩
  omega

/-- Check every número, including repealed ones and those beyond a gap. -/
def NoNextNumero (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧ 0 < src.num ∧
  ∀ p ∈ t.toList, p.key.SameArticle src → p.key.num ≤ src.num

/-- Alíneas are siblings only within the same número (or directly under the article). -/
def NoPreviousAlinea (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧ 0 < src.al ∧
  ∀ p ∈ t.toList, p.key.SameArticle src → p.key.num = src.num → 0 < p.key.al → src.al ≤ p.key.al

/-- The citing article has no suffix and no lower article number in its numbering body. -/
def NoPreviousArticle (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧ 0 < src.art ∧ src.sfx = 0 ∧
  ∀ p ∈ t.toList, p.key.body = src.body → src.art ≤ p.key.art

/-- The entire article lacks this level, even outside the citing provision. -/
def NoNumeros (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧
  ∀ p ∈ t.toList, p.key.SameArticle src → p.key.num = 0

def NoAlineas (t : T) (src : Key) : Prop :=
  (∃ n ∈ t.toList, n.key = src) ∧
  ∀ p ∈ t.toList, p.key.SameArticle src → p.key.al = 0

/-- `k` is an alínea, and its article has an alínea with the same letter under another
número (número 0: directly under the article). A fact about the data only: it says nothing
about what the citing text meant. -/
def AlineaElsewhere (t : T) (k : Key) : Prop :=
  0 < k.al ∧ k.sub = 0 ∧ ∃ n ∈ t.toList, n.key.SameArticle k ∧ n.key.num ≠ k.num ∧ n.key.al = k.al ∧
    n.key.sub = 0 ∧ n.key.dup = 0

/-- One stored alínea `w` is a witness. The kernel looks up that one key instead of
scanning every provision. -/
theorem alinea_elsewhere_of_statusOf? {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true)
    {k w : Key} {s : Status} (h : t.statusOf? w = some s)
    (hw : 0 < k.al ∧ k.sub = 0 ∧ w.SameArticle k ∧ w.num ≠ k.num ∧ w.al = k.al ∧ w.sub = 0 ∧ w.dup = 0) :
    t.AlineaElsewhere k := by
  obtain ⟨n, hn, rfl, -⟩ := exists_of_statusOf? hwf h
  exact ⟨hw.1, hw.2.1, n, hn, hw.2.2⟩

/-- Hierarchy check: every provision below article level has its parent. -/
def closed (t : T) : Bool :=
  t.toList.all fun n => n.key.isArticle || (t.statusOf? n.key.parent).isSome

/-- **Hierarchy.** Every número, alínea or item belongs to a provision that exists. -/
theorem parent_exists {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) (hc : t.closed = true) :
    ∀ n ∈ t.toList, n.key.isArticle = true ∨ ∃ p ∈ t.toList, p.key = n.key.parent := by
  intro n hn
  have := List.all_eq_true.mp hc n hn
  rcases Bool.or_eq_true _ _ ▸ this with h | h
  · exact Or.inl h
  · cases hs : t.statusOf? n.key.parent with
    | none => simp [hs] at h
    | some s =>
      obtain ⟨p, hp, hkey, _⟩ := exists_of_statusOf? hwf hs
      exact Or.inr ⟨p, hp, hkey⟩

end T

/-- A reference, reduced to what the check needs: its id in the dataset and the key
of the provision it points at inside the target instrument. -/
structure Ref where
  id : Nat
  target : Key
  deriving Repr

/-- The references that do not land on a provision in force, with what was found
instead (`none`: no such provision). -/
def exceptions (t : T) (rs : List Ref) : List (Nat × Option Status) :=
  rs.filterMap fun r =>
    match t.statusOf? r.target with
    | some .live => none
    | s => some (r.id, s)

/-- An exception row is emitted exactly when a reference with that id has the
reported lookup result and that result is not live. An id alone need not identify
a unique reference in an arbitrary input list. -/
theorem mem_exceptions_iff {t : T} {rs : List Ref} {id : Nat} {s : Option Status} :
    (id, s) ∈ exceptions t rs ↔
      s ≠ some .live ∧ ∃ r ∈ rs, r.id = id ∧ t.statusOf? r.target = s := by
  unfold exceptions
  rw [List.mem_filterMap]
  constructor
  · rintro ⟨r, hr, h⟩
    cases hs : t.statusOf? r.target with
    | none =>
      simp only [hs, Option.some.injEq, Prod.mk.injEq] at h
      obtain ⟨rfl, rfl⟩ := h
      exact ⟨by simp, r, hr, rfl, hs⟩
    | some status =>
      cases status with
      | live => simp [hs] at h
      | revoked =>
        simp only [hs, Option.some.injEq, Prod.mk.injEq] at h
        obtain ⟨rfl, rfl⟩ := h
        exact ⟨by simp, r, hr, rfl, hs⟩
      | suspended =>
        simp only [hs, Option.some.injEq, Prod.mk.injEq] at h
        obtain ⟨rfl, rfl⟩ := h
        exact ⟨by simp, r, hr, rfl, hs⟩
  · rintro ⟨hnlive, r, hr, rfl, hs⟩
    refine ⟨r, hr, ?_⟩
    rw [hs]
    cases s with
    | none => rfl
    | some status =>
      cases status with
      | live => exact (hnlive rfl).elim
      | revoked => rfl
      | suspended => rfl

/-- Each reported exception has a witness in the reference list. In a
well-formed tree a missing result really has no node with that key, and a
reported status belongs to a node with that key. -/
theorem target_of_mem_exceptions {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true)
    {rs : List Ref} {id : Nat} {s : Option Status} (h : (id, s) ∈ exceptions t rs) :
    s ≠ some .live ∧ ∃ r ∈ rs, r.id = id ∧
      match s with
      | none => ∀ n ∈ t.toList, n.key ≠ r.target
      | some status => ∃ n ∈ t.toList, n.key = r.target ∧ n.status = status := by
  obtain ⟨hnlive, r, hr, hid, hs⟩ := mem_exceptions_iff.mp h
  refine ⟨hnlive, r, hr, hid, ?_⟩
  cases s with
  | none =>
    by_cases hk : r.target.ok = true
    · exact T.absent_of_statusOf? hwf hk hs
    · intro n hn heq
      apply hk
      rw [← heq]
      exact (T.wf_bounds hwf n hn).2.2
  | some status => exact T.exists_of_statusOf? hwf hs

/-- **Resolution.** Every reference that is not listed as an exception points at a
provision that exists in the target instrument and is in force. -/
theorem live_of_not_exception {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) {rs : List Ref}
    {E : List (Nat × Option Status)} (hE : exceptions t rs = E) {r : Ref} (hr : r ∈ rs)
    (hid : r.id ∉ E.map Prod.fst) : ∃ n ∈ t.toList, n.key = r.target ∧ n.status = .live := by
  have hlive : t.statusOf? r.target = some .live := by
    apply Decidable.byContradiction
    intro hn
    apply hid
    rw [← hE]
    exact List.mem_map.mpr ⟨(r.id, t.statusOf? r.target),
      mem_exceptions_iff.mpr ⟨hn, r, hr, rfl, rfl⟩, rfl⟩
  exact T.exists_of_statusOf? hwf hlive

/-! ### Two days

`old` and `new` are the same instrument as two snapshots encode it. A reference is the same
on both days and is looked up by the same target key in both trees: that is how `ptlaw diff`
pairs a citation across days (same citing unit, same words, same target coordinates). -/

/-- The references that landed on a provision in force on the old day and do not on the
new one: the provision is gone, repealed or suspended. -/
def regressions (old new : T) (rs : List Ref) : List Nat :=
  rs.filterMap fun r =>
    if old.statusOf? r.target = some .live ∧ new.statusOf? r.target ≠ some .live then some r.id
    else none

theorem mem_regressions_iff {old new : T} {rs : List Ref} {id : Nat} :
    id ∈ regressions old new rs ↔
      ∃ r ∈ rs, r.id = id ∧ old.statusOf? r.target = some .live ∧ new.statusOf? r.target ≠ some .live := by
  unfold regressions
  rw [List.mem_filterMap]
  constructor
  · rintro ⟨r, hr, h⟩
    by_cases hc : old.statusOf? r.target = some .live ∧ new.statusOf? r.target ≠ some .live
    · rw [ite_eq_left hc, Option.some.injEq] at h
      exact ⟨r, hr, h, hc⟩
    · rw [ite_eq_right hc] at h
      cases h
  · rintro ⟨r, hr, rfl, hc⟩
    exact ⟨r, hr, ite_eq_left hc⟩

/-- **Nothing missed.** When the list the pipeline reports is the one Lean computes, every
reference whose target was in force on the old day and is not in force on the new one is on
it. -/
theorem mem_regressions {old new : T} {lo hi lo' hi' : Nat}
    (hwo : old.wf lo hi = true) (hwn : new.wf lo' hi' = true)
    {rs : List Ref} {R : List Nat} (hR : regressions old new rs = R) {r : Ref} (hr : r ∈ rs)
    (hold : ∃ n ∈ old.toList, n.key = r.target ∧ n.status = .live)
    (hnew : ¬ ∃ n ∈ new.toList, n.key = r.target ∧ n.status = .live) :
    r.id ∈ R := by
  have h1 : old.statusOf? r.target = some .live := (T.statusOf?_eq_some_iff hwo).mpr hold
  have h2 : new.statusOf? r.target ≠ some .live := fun h => hnew ((T.statusOf?_eq_some_iff hwn).mp h)
  rw [← hR]
  exact mem_regressions_iff.mpr ⟨r, hr, rfl, h1, h2⟩

/-- **Nothing extra.** Every id on the computed list belongs to a reference whose target was
in force on the old day and is not in force on the new one. -/
theorem regressed_of_mem_regressions {old new : T} {lo hi lo' hi' : Nat}
    (hwo : old.wf lo hi = true) (hwn : new.wf lo' hi' = true)
    {rs : List Ref} {id : Nat} (h : id ∈ regressions old new rs) :
    ∃ r ∈ rs, r.id = id ∧ (∃ n ∈ old.toList, n.key = r.target ∧ n.status = .live) ∧
      ¬ ∃ n ∈ new.toList, n.key = r.target ∧ n.status = .live := by
  obtain ⟨r, hr, hid, h1, h2⟩ := mem_regressions_iff.mp h
  exact ⟨r, hr, hid, (T.statusOf?_eq_some_iff hwo).mp h1,
    fun hn => h2 ((T.statusOf?_eq_some_iff hwn).mpr hn)⟩

/-- An instrument whose every lookup gives the same answer on both days has no regression,
whatever the references. This is why the generator leaves out the instruments in which no
provision changed key or status. -/
theorem regressions_eq_nil {old new : T} (h : ∀ k, old.statusOf? k = new.statusOf? k)
    (rs : List Ref) : regressions old new rs = [] := by
  unfold regressions
  rw [List.filterMap_eq_nil_iff]
  intro r _
  rw [h r.target]
  exact ite_eq_right fun hc => hc.2 hc.1

/-- Every key of the list names a provision of the instrument. -/
def allPresent (t : T) (ks : List Key) : Bool :=
  ks.all fun k => (t.statusOf? k).isSome

theorem present_of_allPresent {t : T} {lo hi : Nat} (hwf : t.wf lo hi = true) {ks : List Key}
    (h : allPresent t ks = true) : ∀ k ∈ ks, ∃ n ∈ t.toList, n.key = k := by
  intro k hk
  have := List.all_eq_true.mp h k hk
  cases hs : t.statusOf? k with
  | none => simp [hs] at this
  | some s =>
    obtain ⟨n, hn, hkey, _⟩ := T.exists_of_statusOf? hwf hs
    exact ⟨n, hn, hkey⟩

end PtLaw
