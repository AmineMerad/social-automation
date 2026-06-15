# Data Model

## Core Tables

### `posts`

| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment ID |
| created_at | DateTime | Row creation time |
| scheduled_for | DateTime | When to publish |
| published_at | DateTime, nullable | When actually published |
| niche | String | Brand niche at time of creation |
| caption | Text | Base caption |
| image_path | String | Local path to generated image |
| video_path | String, nullable | Local path to TikTok video |
| image_prompt | Text | Prompt used to generate image |
| outstand_post_id | String | Outstand post reference |
| x_text | Text | X/Twitter-specific caption |
| linkedin_text | Text | LinkedIn-specific caption |
| instagram_caption | Text | Instagram caption |
| tiktok_caption | Text | TikTok caption |
| posted_x | Boolean | Posted to X |
| posted_instagram | Boolean | Posted to Instagram |
| posted_linkedin | Boolean | Posted to LinkedIn |
| posted_tiktok | Boolean | Posted to TikTok |
| post_url_x | String | URL of X post |
| post_url_instagram | String | URL of Instagram post |
| post_url_linkedin | String | URL of LinkedIn post |
| post_url_tiktok | String | URL of TikTok post |

### `comments`

| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment ID |
| post_id | Integer (FK → posts.id) | Parent post |
| platform | String | Platform name |
| author | String | Comment author |
| text | Text | Comment body |
| fetched_at | DateTime | When fetched |
| replied | Boolean | Whether replied |
| reply_text | Text, nullable | AI-generated reply |
| replied_at | DateTime, nullable | When reply was posted |

### `brand_assets`

| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment ID |
| filename | String | File name |
| file_path | String (unique) | Full path |
| file_hash | String | SHA-256 hash (first 16 chars) |
| description | Text | Vision-extracted description |
| colors | Text | Comma-separated color hexes |
| tags | Text | Comma-separated tags |
| use_cases | Text | When to reuse this visual |
| visual_style | Text | Style classification |
| team_notes | Text, nullable | Manual team context |
| width | Integer, nullable | Image width |
| height | Integer, nullable | Image height |

### `content_plans`

| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment ID |
| year | Integer | Plan year |
| month | Integer | Plan month |
| status | String | voting / approved / generated |
| finalized_at | DateTime, nullable | When finalized |

### `post_ideas`

| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment ID |
| plan_id | Integer (FK → content_plans.id) | Parent plan |
| day_of_month | Integer | Proposed day |
| title | String | Idea title |
| angle | Text | One-sentence angle |
| category | String | Content pillar |
| rationale | Text | Why this fits |
| reference_asset_ids | Text | Comma-separated asset IDs |
| status | String | proposed / approved / rejected |
| vote_note | Text, nullable | Vote rationale |
| post_id | Integer (FK → posts.id), nullable | Generated post |

## Relationships

```
ContentPlan 1──* PostIdea
PostIdea *──1 Post (optional, after generation)
Post 1──* Comment
]
```

## Future: Polymorphic PostPlatform

To support extensible platforms (WhatsApp, etc.) without schema changes, a `PostPlatform` child table will replace per-platform columns:

```python
class PostPlatform(Base):
    post_id = Column(ForeignKey)
    platform = Column(String)
    text = Column(Text)
    posted = Column(Boolean)
    url = Column(String)
```
