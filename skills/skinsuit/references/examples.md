# Drafts and rewrites

Each pair shows a draft by a model and a rewrite under the rules of
`SKILL.md`. Each rewrite has every fact of its draft, and no new fact.

## An issue comment

Draft:

> Great question! I've dug into this, and here's the thing: the problem
> isn't just the cache — it's that the block lacks the `user.permissions`
> cache context, so every role sees the first cached copy. Ultimately, adding
> the context serves as a robust fix. I also added a test that logs in as two
> roles, ensuring that this never regresses.
>
> Hope this helps!

Rewrite:

> The block lacks the `user.permissions` cache context, so every role sees the
> first cached copy. Adding the context fixes it. The merge request adds a test
> that logs in as two roles.

## A merge request description

Draft:

> This MR introduces a comprehensive overhaul: the token replacement moves
> from the controller into a dedicated service. It's not merely a refactor;
> it's a pivotal step toward a more maintainable codebase. To be clear, no
> public API changes, and the existing kernel tests pass.

Rewrite:

> Moves the token replacement from the controller into a service. The public
> API stays the same. The existing kernel tests pass.

## A code comment

Draft:

> `// We switched to a static cache here to dodge the slow database call, since the same lookup repeats within a request.`

Rewrite:

> `// The same lookup repeats within a request, so the result is cached per request.`

The switch and the slow database call go in the commit message.

## A commit message

Draft:

> `Fixed #3586461 where translations were missing on the first render because they loaded late — highlighting the need for better tests`

Rewrite:

> `fix: #3586461 Load translations before the first render`

## A README paragraph

Draft:

> Nestled at the heart of your workflow, this module seamlessly empowers site
> builders to leverage layout management: it adds a layout field to content
> types, and editors pick a layout for each node.

Rewrite:

> The module adds a layout field to content types. Editors pick a layout for
> each node.
