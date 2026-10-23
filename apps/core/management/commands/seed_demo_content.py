import datetime
import json
from pathlib import Path
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.about.models import BeliefPoint, CallTimelineEntry, SevenMountain
from apps.accounts.models import PrayerRequest, Profile, Testimony
from apps.articles.models import Article, Author
from apps.core.models import Gathering, SiteSettings
from apps.devotions.models import Devotion
from apps.faq.models import FAQ
from apps.library.models import Book
from apps.morning_devotions.models import MorningDevotionSession
from apps.podcasts.models import Episode, PodcastSeries
from apps.videos.models import Video, VideoSeries

User = get_user_model()


class Command(BaseCommand):
    help = "Loads bilingual demonstration content, accounts, and Morning Devotion sessions."

    def add_arguments(self, parser):
        parser.add_argument("--with-admin", action="store_true", help="Create a local demo administrator (admin_demo).")

    def handle(self, *args, **options):
        self.seed_site_settings()
        self.seed_gathering()
        self.seed_devotions()
        self.seed_articles()
        self.seed_podcasts()
        self.seed_videos()
        self.seed_books()
        self.seed_mountains()
        self.seed_beliefs()
        self.seed_timeline()
        self.seed_faqs()
        self.seed_demo_accounts()
        self.seed_morning_devotions()
        if options["with_admin"]:
            self.seed_demo_admin()
        self.stdout.write(self.style.SUCCESS("Demo content seeded successfully."))

    # ------------------------------------------------------------- accounts
    def seed_demo_accounts(self):
        author_user, created = User.objects.get_or_create(
            username="author_demo", defaults={"email": "author_demo@youthtimerevival.rw", "is_active": True},
        )
        if created:
            author_user.set_password("demo-pass-123")
            author_user.save()
        author_user.profile.role = Profile.ROLE_AUTHOR
        author_user.profile.save()

        member_user, created = User.objects.get_or_create(
            username="member_demo", defaults={"email": "member_demo@youthtimerevival.rw", "is_active": True},
        )
        if created:
            member_user.set_password("demo-pass-123")
            member_user.save()
        member_user.profile.role = Profile.ROLE_MEMBER
        member_user.profile.save()

        # An unapproved sign-up, so the admin "pending sign-ups" queue has something to show.
        pending_user, created = User.objects.get_or_create(
            username="pending_demo", defaults={"email": "pending_demo@youthtimerevival.rw", "is_active": False},
        )
        if created:
            pending_user.set_password("demo-pass-123")
            pending_user.save()

        # A pending testimony and an unreviewed prayer request from the demo member.
        Testimony.objects.get_or_create(
            member=member_user, title="Found my two evenings",
            defaults={"body": "I started keeping Wednesday and Sunday evenings for prayer this year, and it changed everything about how I carry the rest of my week."},
        )
        PrayerRequest.objects.get_or_create(
            member=member_user,
            defaults={"body": "Please pray for my family as we go through a difficult season."},
        )
        self.stdout.write("Demo accounts ready (author_demo / member_demo / pending_demo, password demo-pass-123).")

    def seed_demo_admin(self):
        user, created = User.objects.get_or_create(
            username="admin_demo",
            defaults={"email": "admin_demo@example.test", "is_active": True,
                      "is_staff": True, "is_superuser": True},
        )
        if created:
            user.set_password("demo-pass-123")
            user.save()
            user.profile.role = Profile.ROLE_ADMIN
            user.profile.save()
        self.stdout.write("Demo administrator: admin_demo (password demo-pass-123 on initial creation).")

    def seed_morning_devotions(self):
        now = timezone.now()
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        upcoming = timezone.make_aware(datetime.datetime.combine(tomorrow, datetime.time(6, 0)))
        speaker, _ = Author.objects.get_or_create(
            name="YTR Demo Ministry Team",
            defaults={"bio_en": "Sample ministry team for platform demonstrations.",
                      "bio_rw": "Itsinda ry'icyitegererezo ryo kwerekana urubuga."},
        )
        devotion = Devotion.objects.filter(status=Devotion.STATUS_PUBLISHED).order_by("-date").first()
        # Only attach recordings with an actual media source; never advertise empty players.
        episode = Episode.objects.filter(status=Episode.STATUS_PUBLISHED).filter(
            (Q(audio_file__isnull=False) & ~Q(audio_file=""))
            | (Q(audio_url__isnull=False) & ~Q(audio_url="")),
        ).first()
        video = Video.objects.filter(status=Video.STATUS_PUBLISHED).filter(
            (Q(video_file__isnull=False) & ~Q(video_file=""))
            | (Q(youtube_url__isnull=False) & ~Q(youtube_url="")),
        ).first()
        sessions = [
            ("demo-morning-live", "Walking by Faith", "Kugendera mu kwizera", "Hebrews 11:1",
             now - datetime.timedelta(minutes=10), now + datetime.timedelta(minutes=50),
             MorningDevotionSession.STATUS_PUBLISHED, False),
            ("demo-morning-upcoming", "Rooted in Prayer", "Gushinga imizi mu isengesho", "Colossians 4:2",
             upcoming, upcoming + datetime.timedelta(hours=1),
             MorningDevotionSession.STATUS_PUBLISHED, False),
            ("demo-morning-completed", "Peace in Every Season", "Amahoro muri buri gihe", "Philippians 4:6-7",
             now - datetime.timedelta(days=1, hours=1), now - datetime.timedelta(days=1),
             MorningDevotionSession.STATUS_PUBLISHED, True),
            ("demo-morning-draft", "A Generation on Fire", "Igisekuru cyaka umuriro", "Romans 12:11",
             upcoming + datetime.timedelta(days=1), upcoming + datetime.timedelta(days=1, hours=1),
             MorningDevotionSession.STATUS_DRAFT, False),
        ]
        for slug, title_en, title_rw, scripture, start, end, status, completed in sessions:
            MorningDevotionSession.objects.update_or_create(slug=slug, defaults={
                "title_en": title_en, "title_rw": title_rw, "scripture_reference": scripture,
                "description_en": "Demonstration session: prayer, Scripture reading, and encouragement for young people.",
                "description_rw": "Isomo ry'icyitegererezo: isengesho, gusoma Ijambo ry'Imana no gukomeza urubyiruko.",
                "summary_en": "Bring your worries to God in prayer. Give thanks, listen to His Word, and choose one practical act of faith today." if completed else "",
                "summary_rw": "Shyira ibikugora imbere y'Imana mu isengesho. Shimira Imana, wumve Ijambo ryayo, kandi uhitemo igikorwa kimwe cyo kwizera uyu munsi." if completed else "",
                "start_datetime": start, "end_datetime": end, "status": status,
                "language": MorningDevotionSession.LANGUAGE_BILINGUAL,
                "speaker": speaker, "related_devotion": devotion,
                "meet_url": SiteSettings.load().morning_devotion_url if not completed else "",
                "recording_episode": episode if completed else None,
                "recording_video": video if completed else None,
            })
        self.stdout.write("Morning Devotions ready: live, upcoming, completed, and draft (EN/RW).")

    # ---------------------------------------------------------------- core
    def seed_site_settings(self):
        settings = SiteSettings.load()
        settings.contact_email = "hello@youthtimerevival.rw"
        settings.morning_devotion_url = os.environ.get("MORNING_DEVOTION_URL", settings.morning_devotion_url)
        settings.mission_en = (
            "To build hearts on fire for God — raising a generation rooted in prayer, "
            "taught in truth, and sent into every sphere of society."
        )
        settings.mission_rw = (
            "Kubaka imitima yaka umuriro ku bw'Imana — kurera umuryango ushinze imizi "
            "mu isengesho, wigishijwe ukuri, kandi wohererejwe mu bice byose by'imibereho."
        )
        settings.vision_en = (
            "A generation that carries the presence of God from the altar into politics, "
            "education, health, finance, media, security, and entertainment — until revival "
            "is normal, not rare."
        )
        settings.vision_rw = (
            "Umuryango utwara ubuhorane bw'Imana uva ku gicaniro ujya muri politiki, "
            "uburezi, ubuzima, imari, itangazamakuru, umutekano, n'imyidagaduro — kugeza "
            "ubuzima bushya buba ibisanzwe, atari gake."
        )
        settings.save()
        self.stdout.write("Site settings ready.")

    def seed_gathering(self):
        Gathering.objects.filter(title__in=("YTR Fellowship Gathering", "YTR Morning Devotion")).delete()
        for day in (1, 3):
            start = timezone.make_aware(datetime.datetime.combine(
                self._next_weekday(day), datetime.time(5, 30)
            ))
            Gathering.objects.create(
                title="YTR Morning Devotion",
                description="Morning prayer, teaching, and fellowship on Google Meet.",
                location="Google Meet",
                start_datetime=start,
                end_datetime=start + datetime.timedelta(minutes=50),
                recurring=True,
            )
        self.stdout.write("Gathering ready.")

    @staticmethod
    def _next_weekday(weekday):
        today = timezone.localdate()
        days_ahead = (weekday - today.weekday()) % 7
        days_ahead = days_ahead or 7
        return today + datetime.timedelta(days=days_ahead)

    # ------------------------------------------------------------ devotions
    def seed_devotions(self):
        today = timezone.localdate()
        data = [
            dict(
                date=today, verse_ref="Psalm 46:10", is_featured=True,
                verse_text_en="Be still — stop striving long enough to remember who is actually in control.",
                verse_text_rw="Ba amahoro — reka kwihatira gato, wibuke neza uwo ari we ufite ubuyobozi.",
                reflection_en=(
                    "Most of what wears us out isn't the work itself — it's carrying what was "
                    "never ours to carry. The altar is where we put it down. Not because the "
                    "outcome no longer matters, but because Someone else is already holding it. "
                    "Stillness is not passivity; it's a decision to stop managing what God has "
                    "already promised to manage."
                ),
                reflection_rw=(
                    "Ibituruhisha akenshi si umurimo ubwawo — ni uko dukomeza kwikorera ibyo "
                    "tutigeze duhabwa kwikorera. Igicaniro n'aho tubishyira hasi. Ntabwo ari uko "
                    "ibizava muri byo bitakiri ngombwa, ahubwo ni uko hari undi umaze kubifata "
                    "neza. Kuba amahoro ntabwo ari ukudakora ikintu — ni ugufata icyemezo cyo "
                    "kureka kuyobora ibyo Imana isanzwe yasezeranyije kuyobora."
                ),
                prayer_en="Prayer: Lord, what I am carrying that You never asked me to carry, I put it down now. Be God over it. Amen.",
                prayer_rw="Isengesho: Mwami, ibyo nikoreye kandi utambwiye kubikorera, ndabishyize hasi none. Ba Imana kuribyo. Amen.",
            ),
            dict(
                date=today - datetime.timedelta(days=2), verse_ref="John 15:4 — Remain", is_featured=False,
                verse_text_en="Fruit is not something you produce. It's something that happens while you stay.",
                verse_text_rw="Imbuto si ikintu wikorera. Ni ikintu kiba mu gihe ugumye.",
                reflection_en="Fruit is not something you produce. It's something that happens while you stay.",
                reflection_rw="Imbuto si ikintu wikorera. Ni ikintu kiba mu gihe ugumye.",
                prayer_en="Prayer: Lord, teach me to remain. Amen.",
                prayer_rw="Isengesho: Mwami, nyigisha kuguma muri Wowe. Amen.",
            ),
            dict(
                date=today - datetime.timedelta(days=4), verse_ref="1 Kings 19:12 — The Quiet Voice", is_featured=False,
                verse_text_en="God was not in the wind or the fire. He was in the whisper. Don't chase the noise.",
                verse_text_rw="Imana ntiyari mu muyaga cyangwa mu muriro. Yari mu ijwi ryoroheje. Ntukurikire urusaku.",
                reflection_en="God was not in the wind or the fire. He was in the whisper. Don't chase the noise.",
                reflection_rw="Imana ntiyari mu muyaga cyangwa mu muriro. Yari mu ijwi ryoroheje. Ntukurikire urusaku.",
                prayer_en="Prayer: Lord, quiet my heart to hear You. Amen.",
                prayer_rw="Isengesho: Mwami, tuza umutima wanjye kugira ngo nkumve ijwi ryawe. Amen.",
            ),
            dict(
                date=today - datetime.timedelta(days=7), verse_ref="Proverbs 4:23 — Guard Your Heart", is_featured=False,
                verse_text_en="Everything you build flows from one place. Guard it before you build anything else.",
                verse_text_rw="Ibyo wubaka byose bikomoka ahantu hamwe. Harinde mbere yo kubaka ikindi cyose.",
                reflection_en="Everything you build flows from one place. Guard it before you build anything else.",
                reflection_rw="Ibyo wubaka byose bikomoka ahantu hamwe. Harinde mbere yo kubaka ikindi cyose.",
                prayer_en="Prayer: Lord, guard my heart above all else. Amen.",
                prayer_rw="Isengesho: Mwami, rinda umutima wanjye mbere ya byose. Amen.",
            ),
        ]
        for entry in data:
            Devotion.objects.update_or_create(
                date=entry["date"],
                defaults={**entry, "status": Devotion.STATUS_PUBLISHED, "published_at": timezone.now()},
            )
        self.stdout.write("Devotions ready.")

    # ------------------------------------------------------------- articles
    @transaction.atomic
    def seed_articles(self):
        # Keep the full bilingual article in version control, independent of the
        # original Word documents or a developer's Downloads directory.
        source = Path(__file__).resolve().parent.parent / "data" / "creation_of_man.json"
        data = json.loads(source.read_text(encoding="utf-8"))
        slug = data.pop("slug")
        author, _ = Author.objects.get_or_create(name="Youth Time Revival Team")
        article, created = Article.objects.update_or_create(
            slug=slug,
            defaults={
                **data,
                "author": author,
                "status": Article.STATUS_PUBLISHED,
                "submitted_by": None,
                "reviewed_by": None,
                "review_note": "",
                "submitted_at": None,
                "reviewed_at": None,
            },
        )
        if created or article.published_at is None:
            article.published_at = timezone.now()
            article.save(update_fields=["published_at"])
        # This seed intentionally replaces the article collection with the
        # approved Creation of Man article in both languages.
        Article.objects.exclude(pk=article.pk).delete()
        self.stdout.write("Articles replaced: Creation of Man / Iremwa Rya Muntu (featured).")

    # ------------------------------------------------------------- podcasts
    def seed_podcasts(self):
        series_data = [
            dict(
                slug="kanguka", icon="mic", color="#E4572E", order=0,
                title_en="Kanguka", title_rw="Kanguka",
                subtitle_en="The wake-up call series", subtitle_rw="Urukurikirane rwo gukangura",
                description_en="Short, direct episodes meant to interrupt spiritual sleep — start here if you're new to YTR.",
                description_rw="Ibiganiro bigufi, bigaragara neza, bigenewe guhagarika ibitotsi byo mu buryo bw'umwuka — tangirira hano niba uri mushya muri YTR.",
                episodes=[
                    dict(title_en="Wake Up First", title_rw="Banza Ukangurwe",
                         description_en="Why revival always starts with one honest person, not a crowd.",
                         description_rw="Impamvu ubuzima bushya butangirira ku muntu umwe wumva ukuri, atari ku bwinshi.",
                         duration="11 min"),
                    dict(title_en="You Are Not Behind", title_rw="Ntabwo Urengejwe",
                         description_en="Comparing your calling to someone else's timeline will cost you the fire.",
                         description_rw="Kugereranya ihamagara ryawe n'iry'undi bizagutwara umuriro wawe.",
                         duration="9 min"),
                    dict(title_en="Small Rooms, Big Moves", title_rw="Ibyumba Bito, Ibikorwa Bikomeye",
                         description_en="Why God prefers to start things where no one is filming.",
                         description_rw="Impamvu Imana ikunda gutangirira ahantu nta muntu ufata amashusho.",
                         duration="13 min"),
                ],
            ),
            dict(
                slug="altar-talks", icon="flame", color="#1E6E71", order=1,
                title_en="Altar Talks", title_rw="Ibiganiro by'Igicaniro",
                subtitle_en="Conversations on prayer & the secret place", subtitle_rw="Ibiganiro ku isengesho n'ahantu hihishwa",
                description_en="Longer conversations on building and keeping a personal life of prayer.",
                description_rw="Ibiganiro birebire ku kubaka no kubungabunga ubuzima bwite bw'isengesho.",
                episodes=[
                    dict(title_en="Building Your Two Evenings", title_rw="Kubaka Amajoro Yawe Abiri",
                         description_en="A practical conversation on setting apart real time with God.",
                         description_rw="Ikiganiro gifatika ku kugena igihe nyacyo cyo kubana n'Imana.",
                         duration="24 min"),
                    dict(title_en="When Prayer Feels Dry", title_rw="Igihe Isengesho Ryumva Ryumye",
                         description_en="What to do in seasons when the altar feels quiet.",
                         description_rw="Icyo gukora mu bihe igicaniro cyumva gituje.",
                         duration="19 min"),
                    dict(title_en="Faith As A Pillar", title_rw="Ukwizera Nk'Inkingi",
                         description_en="Why faith is a pillar of the altar, not just a feeling.",
                         description_rw="Impamvu ukwizera ari inkingi y'igicaniro, atari uruhame gusa.",
                         duration="21 min"),
                ],
            ),
            dict(
                slug="mountain-conversations", icon="mountain", color="#F6B93B", order=2,
                title_en="Mountain Conversations", title_rw="Ibiganiro by'Imisozi",
                subtitle_en="Interviews across the seven mountains", subtitle_rw="Ibiganiro mu misozi irindwi",
                description_en="Young believers talk about following Christ inside politics, health, media, and more.",
                description_rw="Urubyiruko rwizera ruvuga ku gukurikira Kristo muri politiki, ubuzima, itangazamakuru, n'ibindi.",
                episodes=[
                    dict(title_en="Faith in the Classroom", title_rw="Ukwizera mu Ishuri",
                         description_en="A young teacher on integrity in the education mountain.",
                         description_rw="Umwarimu w'umusore avuga ku bunyangamugayo mu musozi w'uburezi.",
                         duration="27 min"),
                    dict(title_en="Money Without an Idol", title_rw="Amafaranga Adafite Igishushanyo",
                         description_en="A conversation on stewardship in the finance mountain.",
                         description_rw="Ikiganiro ku bugenzuzi mu musozi w'imari.",
                         duration="22 min"),
                    dict(title_en="Camera On, Heart Steady", title_rw="Kamera Ikanze, Umutima Ugumye",
                         description_en="A media creator on staying grounded in the entertainment mountain.",
                         description_rw="Umukozi wo mu itangazamakuru avuga ku kuguma ushinze imizi mu musozi w'imyidagaduro.",
                         duration="18 min"),
                ],
            ),
        ]

        for data in series_data:
            slug = data.pop("slug")
            episodes = data.pop("episodes")
            series, _ = PodcastSeries.objects.update_or_create(slug=slug, defaults=data)
            for i, ep in enumerate(episodes):
                Episode.objects.update_or_create(
                    series=series, title_en=ep["title_en"],
                    defaults=dict(order=i, status=Episode.STATUS_PUBLISHED, published_at=timezone.now(), **ep),
                )
        self.stdout.write("Podcasts ready.")

    # -------------------------------------------------------------- videos
    def seed_videos(self):
        series_data = [
            dict(slug="sunday", color="#241A3D", order=0, title_en="Sunday Gatherings", title_rw="Amateraniro y'Icyumweru",
                 videos=[("The Altar Life", "Ubuzima bw'Igicaniro"), ("Faith As A Pillar", "Ukwizera Nk'Inkingi"), ("Sent to Seven Mountains", "Twoherejwe ku Misozi Irindwi")]),
            dict(slug="testimonies", color="#7A2E17", order=1, title_en="Testimonies", title_rw="Ubuhamya",
                 videos=[("From the Back Row", "Uvuye Inyuma"), ("A Year of Fridays", "Umwaka w'Ukuwagatanu"), ("Still Standing", "Ndacyahagaze")]),
            dict(slug="altarnights", color="#1E6E71", order=2, title_en="Altar Nights", title_rw="Amajoro y'Igicaniro",
                 videos=[("Friday Prayer, Full Room", "Isengesho ry'Ukuwatanu"), ("Waiting Without Noise", "Gutegereza Nta Rusaku"), ("The Whisper", "Ijwi Ryoroheje")]),
        ]
        first = True
        for data in series_data:
            slug = data.pop("slug")
            videos = data.pop("videos")
            series, _ = VideoSeries.objects.update_or_create(slug=slug, defaults=data)
            for i, (title_en, title_rw) in enumerate(videos):
                Video.objects.update_or_create(
                    series=series, title_en=title_en,
                    defaults=dict(
                        title_rw=title_rw, order=i, is_featured=first and i == 0,
                        status=Video.STATUS_PUBLISHED, published_at=timezone.now(),
                    ),
                )
            first = False
        self.stdout.write("Videos ready.")

    # -------------------------------------------------------------- library
    def seed_books(self):
        books = [
            dict(title_en="Bibiliya Yera (The Bible)", title_rw="Bibiliya Yera", icon="book", color="#241A3D",
                 description_en="Scripture, the foundation of everything YTR teaches.",
                 description_rw="Ibyanditswe Byera, urufatiro rw'ibyo YTR yigisha byose.",
                 external_link="https://www.bible.com", link_label_en="Read online", link_label_rw="Soma kuri interineti"),
            dict(title_en="Indirimbo z'Ukwizera (Hymn Book)", title_rw="Indirimbo z'Ukwizera", icon="flame", color="#E4572E",
                 description_en="Hymns sung at the altar and in fellowship gatherings.",
                 description_rw="Indirimbo ziririmbwa ku gicaniro no mu materaniro y'ubusabane."),
            dict(title_en="Umugenzi", title_rw="Umugenzi", icon="mountain", color="#1E6E71",
                 description_en="The Kinyarwanda translation of a classic on the Christian journey.",
                 description_rw="Igitabo cy'ubuzima bw'ukwizera cyahinduwe mu Kinyarwanda."),
            dict(title_en="Imbuto z'Umwuka (Fruit of the Spirit)", title_rw="Imbuto z'Umwuka", icon="river", color="#F6B93B",
                 description_en="A short discipleship guide on character shaped by the Spirit.",
                 description_rw="Igitabo gito cyo kwigisha imico igenwa n'Umwuka."),
            dict(title_en="Amasengesho y'Igicaniro (Altar Prayers)", title_rw="Amasengesho y'Igicaniro", icon="flame", color="#7A2E17",
                 description_en="YTR's own collection of prayers for the personal altar.",
                 description_rw="Amasengesho YTR yateguye ku bw'igicaniro bwite."),
            dict(title_en="Ubuzima bw'Umuyoboke (Life of a Disciple)", title_rw="Ubuzima bw'Umuyoboke", icon="book", color="#544A6C",
                 description_en="A mentorship handbook for small-group leaders.",
                 description_rw="Igitabo cy'ubuyobozi ku bayobozi b'amatsinda mato."),
        ]
        for i, data in enumerate(books):
            Book.objects.update_or_create(title_en=data["title_en"], defaults=dict(order=i, **{k: v for k, v in data.items() if k != "title_en"}))
        self.stdout.write("Books ready.")

    # ------------------------------------------------------------ mountains
    def seed_mountains(self):
        mountains = [
            dict(icon="gavel", name_en="Politics", name_rw="Politiki",
                 description_en="Raising leaders shaped by integrity, not ambition.",
                 description_rw="Kurera abayobozi bashinze imizi mu bunyangamugayo."),
            dict(icon="mask", name_en="Entertainment", name_rw="Imyidagaduro",
                 description_en="Reflecting beauty and creativity, not just noise.",
                 description_rw="Kwerekana ubwiza n'ubushobozi, atari urusaku gusa."),
            dict(icon="cap", name_en="Education", name_rw="Uburezi",
                 description_en="Teaching wisdom, not only information.",
                 description_rw="Kwigisha ubwenge, atari amakuru gusa."),
            dict(icon="heart", name_en="Health", name_rw="Ubuzima",
                 description_en="Whole-person wellbeing rooted in God.",
                 description_rw="Ubuzima bwuzuye bushingiye ku Mana."),
            dict(icon="coin", name_en="Finance", name_rw="Imari",
                 description_en="Stewardship, not an idol.",
                 description_rw="Ubugenzuzi, atari igishushanyo."),
            dict(icon="shield", name_en="Security", name_rw="Umutekano",
                 description_en="Guarding peace, protecting the vulnerable.",
                 description_rw="Kurinda amahoro, no kurengera abadafite ubushobozi."),
            dict(icon="wave", name_en="Communication & Media", name_rw="Itangazamakuru",
                 description_en="Carrying good news to where people already are.",
                 description_rw="Gutwara ubutumwa bwiza aho abantu basanzwe bari."),
        ]
        for i, data in enumerate(mountains):
            SevenMountain.objects.update_or_create(name_en=data["name_en"], defaults=dict(order=i, **{k: v for k, v in data.items() if k != "name_en"}))
        self.stdout.write("Seven mountains ready.")

    # ------------------------------------------------------------- beliefs
    def seed_beliefs(self):
        beliefs = [
            dict(title_en="Scripture", title_rw="Ibyanditswe Byera",
                 description_en="The Bible is God's inspired word and our final authority for faith and life.",
                 description_rw="Bibiliya n'ijambo ry'Imana ryahumetswe kandi ni ryo shingiro ry'ukwizera n'ubuzima bwacu."),
            dict(title_en="One God, three persons", title_rw="Imana Imwe, Abantu Batatu",
                 description_en="We worship one God who exists eternally as Father, Son, and Holy Spirit.",
                 description_rw="Dusenga Imana imwe ibaho iteka nka Data, Umwana, n'Umwuka Wera."),
            dict(title_en="Salvation", title_rw="Agakiza",
                 description_en="We are saved by grace, through faith in Jesus Christ alone.",
                 description_rw="Dukizwa n'ubuntu, binyuze mu kwizera Yesu Kristo gusa."),
            dict(title_en="The altar", title_rw="Igicaniro",
                 description_en="A daily, personal life of prayer — not only gathering in a crowd — is where this movement begins and stays alive.",
                 description_rw="Ubuzima bw'isengesho bwa buri munsi, bwite — atari gusa guteranira mu bwinshi — niho uyu muvuko utangirira kandi ugakomeza kubaho."),
            dict(title_en="The Holy Spirit", title_rw="Umwuka Wera",
                 description_en="The Holy Spirit is present and active today, empowering holy living and mission.",
                 description_rw="Umwuka Wera arahari kandi arakora muri iki gihe, ugatanga imbaraga zo kubaho no gukora umurimo."),
            dict(title_en="Sent, not hidden", title_rw="Twoherejwe, Ntitwihishe",
                 description_en="The Church is sent into every sphere of society — not withdrawn from it.",
                 description_rw="Itorero ryoherejwe mu bice byose by'imibereho — ntabwo ryikuye muri byo."),
        ]
        for i, data in enumerate(beliefs):
            BeliefPoint.objects.update_or_create(title_en=data["title_en"], defaults=dict(order=i, **{k: v for k, v in data.items() if k != "title_en"}))
        self.stdout.write("Beliefs ready.")

    # ------------------------------------------------------------- timeline
    def seed_timeline(self):
        entries = [
            dict(
                year="2020", order=0,
                body_en=(
                    "A calling arrived that year, insisting on one thing: become a builder of hearts. "
                    "It didn't come as a plan or a program — it came as a fire that made staying "
                    "comfortable impossible. The journey out of that fire was a journey toward "
                    "becoming a person shaped by God first, before being useful to anyone else."
                ),
                body_rw=(
                    "Urugendo yakuyemo intego zo kugira imbaraga zumutima (1. Kuba umuntu w'Imana "
                    "otherwise you can be lost)."
                ),
            ),
            dict(
                year="2021", order=1,
                body_en=(
                    "Around eight in the evening, a promise came: a gift was coming. Two days a week "
                    "were set apart to be spent with God alone in the secret place — not in the crowd "
                    "— on Wednesdays and Sundays. The first of those days carried a single instruction: "
                    "Youth Time Revival. A year of learning to listen, learning fellowship, and an altar "
                    "of prayer was born every Friday, held up by three pillars — prayer, faith, and the "
                    "Holy Spirit. The second time those words came, they came as a confrontation: too "
                    "many young people had been shown a counterfeit version of faith, dressed as "
                    "religion, and told that was the ceiling. The answer was revival — not an event, "
                    "but a reformation of spirit, soul, and body. And with it came a sending: to seven "
                    "mountains — politics, entertainment, education, health, finance, security, and "
                    "communication & media — carrying not a slogan, but a changed life."
                ),
                body_rw=(
                    "Around 8pm, he heard God telling him, he will receive a gift. Imana imuha iminsi "
                    "ibiri mu cyumweru yo kubana n'Imana muri temple alone not in masses (Wednesday and "
                    "Sunday). Ubuzima bw'ikinyoma bwa system ya ma dini, narabubonye ndabumenya "
                    "ndabuhishurirwa, byazanywe no kubana n'Imana no gutindana n'Imana mbona ibibirimo. "
                    "Igisubizo ni revival; ububyutse. Revival ni reformation y'Umwuka, ubugingo "
                    "n'umubiri. Nitutemera guterwa tuzahusha. Nzakomeza nkurikirane icy'Umwuka … "
                    "kugarura ishusho y'Imana mu bantu."
                ),
            ),
        ]
        for data in entries:
            CallTimelineEntry.objects.update_or_create(year=data["year"], defaults=data)
        self.stdout.write("Call timeline ready.")

    # ------------------------------------------------------------------ faq
    def seed_faqs(self):
        faqs = [
            dict(question_en="What is Youth Time Revival?", question_rw="Youth Time Revival ni iki?",
                 answer_en="A youth-led movement built around a personal, daily life of prayer — not a single event — that trains young people through teaching, mentorship, and community, and sends them into every part of society.",
                 answer_rw="Ni umuvuko w'urubyiruko ushingiye ku isengesho rya buri munsi, ryihariye — atari igikorwa kimwe gusa — utoza urubyiruko binyuze mu nyigisho, ubuyobozi hafi, n'ubusabane, ukanabohereza mu bice byose by'imibereho.",
                 is_highlighted=True),
            dict(question_en="Do I need to belong to a church to join YTR?", question_rw="Ese ngomba kuba mu itorero kugira ngo njye muri YTR?",
                 answer_en="No. YTR is a movement, not a denomination — young people from any church background are welcome.",
                 answer_rw="Oya. YTR ni umuvuko, ntabwo ari idini — urubyiruko ruva mu matorero atandukanye rwakirwa neza."),
            dict(question_en="What happens at a fellowship gathering?", question_rw="Ni iki kiba mu iteraniro ry'ubusabane?",
                 answer_en="Worship, teaching, open prayer, and time to be known — not just attend.",
                 answer_rw="Iramire, inyigisho, isengesho rifunguye, n'igihe cyo kumenyekana — ntabwo ari uguhagera gusa."),
            dict(question_en="Is YTR only in one city?", question_rw="Ese YTR iri mu mujyi umwe gusa?",
                 answer_en="YTR started locally, but the podcast, articles, and videos are built to reach anyone, anywhere.",
                 answer_rw="YTR yatangiriye ahantu hamwe, ariko podcast, ibyanditswe, na videwo byubatswe kugira ngo bigere ku muntu wese, ahantu hose."),
            dict(question_en="Can I read the articles only in Kinyarwanda?", question_rw="Ese nshobora gusoma ibyanditswe mu Kinyarwanda gusa?",
                 answer_en="Yes — use the EN / KN switch at the top of the page; every article is written in both languages.",
                 answer_rw="Yego — koresha ibuto EN / KN hejuru y'urupapuro; buri gyanditswe ryanditswe mu ndimi zombi."),
            dict(question_en="How do I get involved or serve?", question_rw="Nabigenza nte kugira ngo mfashe cyangwa nkore umurimo?",
                 answer_en="Come to a gathering and speak with the team — most serving starts with showing up consistently.",
                 answer_rw="Za mu iteraniro uganire n'itsinda — imirimo myinshi itangira n'ugaragara buri gihe."),
            dict(question_en="Can I submit a testimony?", question_rw="Ese nashobora kohereza ubuhamya bwanjye?",
                 answer_en="Yes — send it through the contact form and our team will follow up.",
                 answer_rw="Yego — bwohereze binyuze mu ifishi yo kutwandikira, itsinda ryacu rikurikirane."),
            dict(question_en="How can I support YTR financially?", question_rw="Nabasha nte gutera inkunga YTR mu by'imari?",
                 answer_en="Reach out through the contact section for current giving details.",
                 answer_rw="Twandikire binyuze mu gice cyo kuvugana natwe kugira ngo tugusobanurire uburyo."),
            dict(question_en="Where can I listen to Kanguka?", question_rw="Nabasha he kumva Kanguka?",
                 answer_en="The Podcasts section lists every episode; streaming links are being added as they go live.",
                 answer_rw="Igice cya Podcast kirimo ibiganiro byose; imiyoboro yo kumva izongerwaho uko igenda itangira gukora."),
        ]
        for i, data in enumerate(faqs):
            FAQ.objects.update_or_create(question_en=data["question_en"], defaults=dict(order=i, **{k: v for k, v in data.items() if k != "question_en"}))
        self.stdout.write("FAQs ready.")
