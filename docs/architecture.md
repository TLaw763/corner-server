# Architecture

> The first version is drafted at the bootstrap session, after D-001 to D-005. Update it in the same PR as any structural change.

## Overview
_One paragraph and, if it helps, a small diagram: the main parts and how a request or job flows through them._

## Components
_Each part: what it does, where its code lives, what it depends on._

## Data
_What's stored, where, the main entities, and how it's backed up (D-003)._

## External services
_APIs, auth providers, hosting, email, payments. What happens when each is down._

## Shape that keeps it testable
Keep the core logic free of framework, network and database calls where you can, behind thin adapters. Most bugs are then caught by fast tests the assistant runs alone, and the parts that need a real environment stay small.

## Environments and deployment
_Local, preview, production: how code gets to each (D-002)._
