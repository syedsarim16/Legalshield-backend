"""Statute records for the PPC and CrPC, and an idempotent seeder.

SOURCE
  Text of each section is taken from the consolidated Acts published by the
  Sindh Judicial Academy (Government of Sindh), sja.gos.pk:
    * Pakistan Penal Code (XLV of 1860), amended up to 14 December 2023
    * Code of Criminal Procedure (V of 1898), amended up to 31 December 2022
  Classifications of PPC offences come from CrPC Schedule II (columns 3, 5 and 8:
  arrest without warrant = cognizable, bailable, court by which triable) and
  compoundability from CrPC section 345 (sub-section (1) = compoundable by the
  parties; sub-section (2) = only with the permission of the Court; anything not
  listed is not compoundable, s.345(7)).

  Only PDF-extraction artefacts were repaired (words split by stray spaces,
  out-of-order lines, amendment footnote numbers and "* * *" omission marks).
  Where the source itself contains an apparent misprint and it was corrected, or
  where Schedule II and the amended section disagree, this is stated in the
  record's `review_notes`.

LEGAL REVIEW
  None of these records has been reviewed by a qualified legal advisor.
  Every record is seeded with reviewed_by_advisor=False and
  review_status="pending_legal_review". They must not be described as verified
  legal content until an advisor has checked them against the official Pakistan
  Code and an administrator has recorded that review.

SEEDING RULES (safe to run on every start-up)
  * one row per (law, section_number) - enforced by a unique constraint;
  * missing records are inserted;
  * existing records are updated to match this file, so corrections here take
    effect - EXCEPT records an administrator has edited (edited_by_admin=True),
    which are never overwritten;
  * the 13 old placeholder fixtures (version "fixture-...") that are not part of
    this dataset are removed unless an administrator has edited them.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Compoundability, ReviewStatus, StatuteSection

PPC_SOURCE = (
    "Pakistan Penal Code (XLV of 1860), consolidated text amended up to 14 December 2023, "
    "Sindh Judicial Academy (sja.gos.pk); classification from CrPC Schedule II and s.345"
)
CRPC_SOURCE = (
    "Code of Criminal Procedure (V of 1898), consolidated text amended up to 31 December 2022, "
    "Sindh Judicial Academy (sja.gos.pk)"
)
PPC_VERSION = "sja-ppc-2023-12-14"
CRPC_VERSION = "sja-crpc-2022-12-31"
PENDING_NOTE = "Pending review by a qualified legal advisor against the official Pakistan Code."

C = Compoundability.COMPOUNDABLE.value
CP = Compoundability.WITH_COURT_PERMISSION.value
NC = Compoundability.NON_COMPOUNDABLE.value

ANY_MAGISTRATE = "Any Magistrate"
MAG_1_2 = "Magistrate of the first or second class"
MAG_1 = "Magistrate of the first class"
SESSIONS = "Court of Session"
SESSIONS_OR_MAG_1 = "Court of Session or Magistrate of the first class"

CH_PPC_II = "Chapter II - General Explanations"
CH_PPC_XVI = "Chapter XVI - Of Offences Affecting the Human Body"
CH_PPC_XVII = "Chapter XVII - Of Offences Against Property"
CH_PPC_XVIII = "Chapter XVIII - Of Offences Relating to Documents and to Trade or Property Marks"
CH_PPC_XXI = "Chapter XXI - Of Defamation"
CH_PPC_XXII = "Chapter XXII - Of Criminal Intimidation, Insult and Annoyance"
CH_PPC_XXIII = "Chapter XXIII - Of Attempts to Commit Offences"
CH_CRPC_V = "Chapter V - Of Arrest, Escape and Retaking"
CH_CRPC_XIV = "Chapter XIV - Information to the Police and their Powers to Investigate"
CH_CRPC_XXXVII = "Chapter XXXVII - Directions of the Nature of a Habeas Corpus"
CH_CRPC_XXXIX = "Chapter XXXIX - Of Bail"
CH_CRPC_XLVI = "Chapter XLVI - Miscellaneous"


def _ppc(number, title, chapter, text, *, kind="offence", cognizable=None, bailable=None,
         compoundable=None, trial_court=None, punishment=None, notes=None):
    return {
        "law": "PPC", "section_number": number, "title": title, "chapter": chapter, "text_en": text,
        "kind": kind, "cognizable": cognizable, "bailable": bailable, "compoundable": compoundable,
        "trial_court": trial_court, "punishment": punishment, "source_ref": PPC_SOURCE,
        "version": PPC_VERSION, "review_notes": " ".join(filter(None, [notes, PENDING_NOTE])),
    }


def _crpc(number, title, chapter, text, *, notes=None):
    return {
        "law": "CrPC", "section_number": number, "title": title, "chapter": chapter, "text_en": text,
        "kind": "procedure", "cognizable": None, "bailable": None, "compoundable": None,
        "trial_court": None, "punishment": None, "source_ref": CRPC_SOURCE,
        "version": CRPC_VERSION, "review_notes": " ".join(filter(None, [notes, PENDING_NOTE])),
    }


PPC_SECTIONS = [
    _ppc(
        "34", "Acts done by several persons in furtherance of common intention", CH_PPC_II,
        "When a criminal act is done by several persons, in furtherance of the common intention of all, "
        "each of such persons is liable for that act in the same manner as if it were done by him alone.",
        kind="general",
    ),
    _ppc(
        "300", "Qatl-e-amd", CH_PPC_XVI,
        "Whoever, with the intention of causing death or with the intention of causing bodily injury to a "
        "person, by doing an act which in the ordinary course of nature is likely to cause death, or with the "
        "knowledge that his act is so imminently dangerous that it must in all probability cause death, causes "
        "the death of such person, is said to commit qatl-e-amd.",
        kind="definition",
    ),
    _ppc(
        "302", "Punishment of qatl-e-amd", CH_PPC_XVI,
        "Whoever commits qatl-e-amd shall, subject to the provisions of this Chapter be—\n"
        "(a) punished with death as qisas;\n"
        "(b) punished with death or imprisonment for life as ta'zir having regard to the facts and "
        "circumstances of the case, if the proof in either of the forms specified in section 304 is not "
        "available; or\n"
        "(c) punished with imprisonment of either description for a term which may extend to twenty-five "
        "years, where according to the Injunctions of Islam the punishment of qisas is not applicable;\n"
        "Provided that nothing in clause (c) shall apply where the principle of fasad-fil-arz is attracted and "
        "in such cases only clause (a) or clause (b) shall apply.",
        cognizable=True, bailable=False, compoundable=CP, trial_court=SESSIONS,
        punishment="Qisas, or death, imprisonment for life or imprisonment up to twenty-five years.",
        notes="Source misprints corrected: clause (b) reads 'death for imprisonment' (corrected to 'death or "
              "imprisonment'); proviso reads 'shal' (corrected to 'shall'). Compoundable only by the heirs of the "
              "victim, subject to section 311 PPC (CrPC s.345(2)).",
    ),
    _ppc(
        "316", "Punishment for qatl shibh-i-amd", CH_PPC_XVI,
        "Whoever commits qatl shibh-i-amd shall be liable to diyat and may also be punished with imprisonment of "
        "either description for a term which may extend to twenty-five years as ta'zir.",
        cognizable=True, bailable=False, compoundable=CP, trial_court=SESSIONS,
        punishment="Diyat, and imprisonment of either description which may extend to twenty-five years as ta'zir.",
        notes="Schedule II still states 'fourteen years'; the amended section provides twenty-five years, which is "
              "used here. Source spells the offence 'shibh-I-'amd' / 'shibh-'amd'. Compoundable by the heirs of "
              "the victim with the Court's permission (CrPC s.345(2)).",
    ),
    _ppc(
        "319", "Punishment for qatl-i-khata", CH_PPC_XVI,
        "Whoever commits qatl-i-khata shall be liable to diyat:\n"
        "Provided that, where qatl-i-khata is committed by any rash or negligent act, other than rash or "
        "negligent driving, the offender may, in addition to diyat, also be punished with imprisonment of either "
        "description for a term which may extend to five years as ta'zir.",
        cognizable=True, bailable=True, compoundable=CP, trial_court=SESSIONS,
        punishment="Diyat, and imprisonment of either description for five years.",
    ),
    _ppc(
        "320", "Punishment for qatl-i-khata by rash or negligent driving", CH_PPC_XVI,
        "Whoever commits qatl-i-khata by rash or negligent driving shall, having regard to the facts and "
        "circumstances of the case, in addition to diyat, be punished with imprisonment of either description "
        "for a term which may extend to ten years.",
        cognizable=True, bailable=True, compoundable=CP, trial_court=SESSIONS,
        punishment="Diyat, and imprisonment of either description for ten years.",
        notes="Schedule II column 7 says 'Compoundable'; CrPC s.345(2) requires the Court's permission.",
    ),
    _ppc(
        "322", "Punishment for qatl-bis-sabab", CH_PPC_XVI,
        "Whoever commits qatl-bis-sabab shall be liable to diyat.",
        cognizable=True, bailable=False, compoundable=CP, trial_court=SESSIONS, punishment="Diyat.",
    ),
    _ppc(
        "324", "Attempt to commit qatl-i-amd", CH_PPC_XVI,
        "Whoever does any act with such intention or knowledge, and under such circumstances, that, if he by "
        "that act caused qatl, he would be guilty of qatl-i-amd, shall be punished with imprisonment of either "
        "description for a term which may extend to ten years but shall not be less than five years if the "
        "offence has been committed in the name or on the pretext of honour and shall also be liable to fine, "
        "and, if hurt is caused to any person by such act, the offender shall, in addition to the imprisonment "
        "and fine as aforesaid, be liable to the punishment provided for the hurt caused:\n"
        "Provided that, where the punishment for the hurt is qisas which is not executable, the offender shall "
        "be liable to arsh and may also be punished with imprisonment of either description for a term which "
        "may extend to seven years.",
        cognizable=True, bailable=False, compoundable=CP, trial_court=SESSIONS,
        punishment="Imprisonment of either description for ten years (not less than five years if committed in "
                   "the name or on the pretext of honour), and fine; plus the punishment for any hurt caused.",
        notes="Source misprints corrected: 'imprisonment for either description' and 'ten year'. The trial-court "
              "column for this row is truncated in the source PDF; 'Court of Session' follows the 'Ditto' chain "
              "from s.302 and must be confirmed.",
    ),
    _ppc(
        "341", "Punishment for wrongful restraint", CH_PPC_XVI,
        "Whoever wrongfully restrains any person, shall be punished with simple imprisonment for a term which "
        "may extend to one month, or with fine which may extend to one thousand five hundred rupees, or with both.",
        cognizable=True, bailable=True, compoundable=C, trial_court=ANY_MAGISTRATE,
        punishment="Simple imprisonment for one month, or fine of 1,500 rupees, or both.",
        notes="Source heading reads 'Punishment wrongful restrains'.",
    ),
    _ppc(
        "342", "Punishment for wrongful confinement", CH_PPC_XVI,
        "Whoever wrongfully confines any person, shall be punished with imprisonment of either description for a "
        "term which may extend to one year, or with fine which may extend to three thousand rupees, or with both.",
        cognizable=True, bailable=True, compoundable=C, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for one year, or fine of 3,000 rupees, or both.",
    ),
    _ppc(
        "354", "Assault or criminal force to woman with intent to outrage her modesty", CH_PPC_XVI,
        "Whoever assaults or uses criminal force to any woman, intending to outrage or knowing it to be likely "
        "that he will thereby outrage her modesty, shall be punished with imprisonment of either description for "
        "a term which may extend to two years, or with fine, or with both.",
        cognizable=True, bailable=True, compoundable=NC, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for two years, or fine, or both.",
    ),
    _ppc(
        "354-A", "Assault or use of criminal force to woman and stripping her of her clothes", CH_PPC_XVI,
        "Whoever assaults or uses criminal force to any woman and strips her of her clothes and, in that "
        "condition, exposes her to the public view, shall be punished with death or with imprisonment for life, "
        "and shall also be liable to fine.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=SESSIONS,
        punishment="Death or imprisonment for life, and fine.",
        notes="Source reads 'to any women' (corrected to 'woman').",
    ),
    _ppc(
        "365", "Kidnapping or abducting with intent secretly and wrongfully to confine person", CH_PPC_XVI,
        "Whoever kidnaps or abducts any person with intent to cause that person to be secretly and wrongfully "
        "confined, shall be punished with imprisonment of either description for a term which may extend to "
        "seven years, and shall also be liable to fine.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=SESSIONS_OR_MAG_1,
        punishment="Imprisonment of either description for seven years, and fine.",
    ),
    _ppc(
        "379", "Punishment for theft", CH_PPC_XVII,
        "Whoever commits theft shall be punished with imprisonment of either description for a term which may "
        "extend to three years, or with fine or with both.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=ANY_MAGISTRATE,
        punishment="Imprisonment of either description for three years, or fine, or both.",
    ),
    _ppc(
        "380", "Theft in dwelling house, etc.", CH_PPC_XVII,
        "Whoever commits theft in any building, tent or vessel, which building, tent or vessel is used as a human "
        "dwelling, or used for the custody of property shall be punished with imprisonment of either description "
        "for a term which may extend to seven years, and shall also be liable to fine.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=ANY_MAGISTRATE,
        punishment="Imprisonment of either description for seven years, and fine.",
    ),
    _ppc(
        "382", "Theft after preparation made for causing death, hurt or restraint in order to the committing of "
        "the theft", CH_PPC_XVII,
        "Whoever commits theft, having made preparation for causing death, or hurt, or restraint, or fear of "
        "death, or of hurt, or of restraint, to any person, in order to the committing of such theft, or in order "
        "to the effecting of his escape after the committing of such theft, or in order to the retaining of "
        "property taken by such theft, shall be punished with rigorous imprisonment for a term which may extend "
        "to ten years and shall also be liable to fine.\n"
        "Illustrations\n"
        "(a) A commits theft on property in Z's possession; and, while committing the theft, he has a loaded "
        "pistol under his garment having provided this pistol for the purpose of hurting Z in case Z should "
        "resist. A has committed the offence defined in this section.\n"
        "(b) A picks Z's pocket, having posted several of his companions near him in order that they may restrain "
        "Z, if Z should perceive what is passing and should resist, or should attempt to apprehend A. A has "
        "committed the offence defined in this section.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=SESSIONS_OR_MAG_1,
        punishment="Rigorous imprisonment for ten years, and fine.",
    ),
    _ppc(
        "384", "Punishment for extortion", CH_PPC_XVII,
        "Whoever commits extortion shall be punished with imprisonment of either description for a term which "
        "may extend to three years, or with fine, or with both.",
        cognizable=False, bailable=True, compoundable=NC, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for three years, or fine, or both.",
    ),
    _ppc(
        "392", "Punishment for robbery", CH_PPC_XVII,
        "Whoever commits robbery shall be punished with rigorous imprisonment for a term which shall not be less "
        "than three years nor more than ten years, and shall also be liable to fine; and, if the robbery be "
        "committed on the highway the imprisonment may be extended to fourteen years.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=SESSIONS_OR_MAG_1,
        punishment="Rigorous imprisonment of not less than three nor more than ten years, and fine; up to "
                   "fourteen years if committed on the highway.",
        notes="Schedule II gives 'Rigorous imprisonment for 10 years' and, on the highway between sunset and "
              "sunrise, 14 years; the minimum of three years comes from the amended section.",
    ),
    _ppc(
        "395", "Punishment for dacoity", CH_PPC_XVII,
        "Whoever commits dacoity shall be punished with imprisonment for life, or with rigorous imprisonment for "
        "a term which shall not be less than four years nor more than ten years, and shall also be liable to fine.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=SESSIONS_OR_MAG_1,
        punishment="Imprisonment for life, or rigorous imprisonment of not less than four nor more than ten years, "
                   "and fine.",
        notes="Schedule II row for s.395 is 'Ditto' in every column; values follow the chain to s.392 and must be "
              "confirmed.",
    ),
    _ppc(
        "406", "Punishment for criminal breach of trust", CH_PPC_XVII,
        "Whoever commits criminal breach of trust shall be punished with imprisonment of either description for a "
        "term which may extend to seven years, or with fine, or with both.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for seven years, or fine, or both.",
        notes="Schedule II still states 'three years'; the amended section provides seven years, which is used here.",
    ),
    _ppc(
        "411", "Dishonestly receiving stolen property", CH_PPC_XVII,
        "Whoever dishonestly receives or retains any stolen property, knowing or having reason to believe the "
        "same to be stolen property, shall be punished with imprisonment of either description for a term which "
        "may extend to three years, or with fine, or with both.",
        cognizable=True, bailable=False, compoundable=NC, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for three years, or fine, or both.",
    ),
    _ppc(
        "420", "Cheating and dishonestly inducing delivery of property", CH_PPC_XVII,
        "Whoever cheats and thereby dishonestly induces the person deceived to deliver any property to any "
        "person, or to make, alter or destroy the whole or any part of a valuable security, or anything which is "
        "signed or sealed, and which is capable of being converted into a valuable security, shall be punished "
        "with imprisonment of either description for a term which may extend to seven years, and shall also be "
        "liable to fine.",
        cognizable=True, bailable=True, compoundable=CP, trial_court=SESSIONS_OR_MAG_1,
        punishment="Imprisonment of either description for seven years, and fine.",
        notes="Schedule II row for s.420 reads 'Bailable' in the source while s.419 was amended to 'Not bailable'; "
              "bailability must be confirmed by the legal advisor.",
    ),
    _ppc(
        "427", "Mischief causing damage to the amount of fifty rupees", CH_PPC_XVII,
        "Whoever commits mischief and thereby causes loss or damage to the amount of fifty rupees or upwards, "
        "shall be punished with imprisonment of either description for a term which may extend to two years, or "
        "with fine, or with both.",
        cognizable=False, bailable=True, compoundable=C, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for two years, or fine, or both.",
        notes="Compoundable by the person to whom the loss is caused only when the only loss or damage is to a "
              "private person (CrPC s.345(1)).",
    ),
    _ppc(
        "447", "Punishment for criminal trespass", CH_PPC_XVII,
        "Whoever commits criminal trespass shall be punished with imprisonment of either description for a term "
        "which may extend to three months, or with fine which may extend to one thousand five hundred rupees, or "
        "with both.",
        cognizable=True, bailable=True, compoundable=C, trial_court=ANY_MAGISTRATE,
        punishment="Imprisonment of either description for three months, or fine of 1,500 rupees, or both.",
    ),
    _ppc(
        "448", "Punishment for house-trespass", CH_PPC_XVII,
        "Whoever commits house-trespass shall be punished with imprisonment of either description for a term "
        "which may extend to one year, or with fine which may extend to three thousand rupees, or with both.",
        cognizable=True, bailable=True, compoundable=C, trial_court=ANY_MAGISTRATE,
        punishment="Imprisonment of either description for one year, or fine of 3,000 rupees, or both.",
    ),
    _ppc(
        "489-F", "Dishonestly issuing a cheque", CH_PPC_XVIII,
        "Whoever dishonestly issues a cheque towards re-payment of a loan or fulfillment of an obligation which is "
        "dishonoured on presentation, shall be punishable with imprisonment which may extend to three years, or "
        "with fine, or with both, unless he can establish, for which the burden of proof shall rest on him, that "
        "he had made arrangements with his bank to ensure that the cheque would be honoured and that the bank was "
        "at fault in not honouring the cheque.",
        cognizable=True, bailable=False, compoundable=C, trial_court=MAG_1,
        punishment="Imprisonment which may extend to three years, or fine, or both.",
        notes="The Schedule II row for s.489-F is 'Ditto' and its bailable column could not be read cleanly from "
              "the source PDF; cognizable / non-bailable follow the preceding s.489-E row and must be confirmed. "
              "Compoundable by the person in whose favour the cheque was issued (CrPC s.345(1)).",
    ),
    _ppc(
        "500", "Punishment for defamation", CH_PPC_XXI,
        "Whoever defames another shall be punished with simple imprisonment for a term which may extend to two "
        "years, or with fine, or with both.\n"
        "Provided that the originator of the defamatory imputation shall be punished with imprisonment of either "
        "description for a term which may extend to five years, or with fine which shall not be less than one "
        "hundred thousand rupees, or with both.\n"
        "Explanation. \"Originator\" means the initiator of a defamatory imputation.",
        cognizable=False, bailable=True, compoundable=C, trial_court=SESSIONS,
        punishment="Simple imprisonment for two years, or fine, or both; for the originator, imprisonment of "
                   "either description for five years, or fine of not less than 100,000 rupees, or both.",
    ),
    _ppc(
        "504", "Intentional insult with intent to provoke breach of the peace", CH_PPC_XXII,
        "Whoever intentionally insults, and thereby gives provocation to any person, intending or knowing it to be "
        "likely that such provocation will cause him to break the public peace, or to commit any other offence, "
        "shall be punished with imprisonment of either description for a term which may extend to two years, or "
        "with fine, or with both.",
        cognizable=False, bailable=True, compoundable=C, trial_court=ANY_MAGISTRATE,
        punishment="Imprisonment of either description for two years, or fine, or both.",
    ),
    _ppc(
        "506", "Punishment for criminal intimidation", CH_PPC_XXII,
        "Whoever commits the offence of criminal intimidation shall be punished with imprisonment of either "
        "description for a term which may extend to two years, or with fine, or with both;\n"
        "and if the threat be to cause death or grievous hurt, or to cause the destruction of any property by "
        "fire, or to cause an offence punishable with death or imprisonment for life, or with imprisonment for a "
        "term which may extend to seven years, or to impute unchastity to a woman, shall be punished with "
        "imprisonment of either description for a term which may extend to seven years, or with fine, or with "
        "both.",
        cognizable=False, bailable=True, compoundable=C, trial_court=MAG_1_2,
        punishment="Imprisonment of either description for two years, or fine, or both; seven years where the "
                   "threat is to cause death or grievous hurt, etc.",
        notes="Two Schedule II rows: (1) simple criminal intimidation - compoundable by the person intimidated, "
              "Magistrate of the first or second class; (2) threat to cause death or grievous hurt, etc. - NOT "
              "compoundable (CrPC s.345(1) excludes it), Court of Session or Magistrate of the first class. The "
              "classification fields hold row (1). The marginal note 'If threat be to cause death or grievous "
              "hurt, etc.' is omitted from the text.",
    ),
    _ppc(
        "509", "Insulting modesty or causing sexual harassment", CH_PPC_XXII,
        "Whoever,—\n"
        "(i) intending to insult the modesty of any woman, utters any word, makes any sound or gesture, or exhibits "
        "any object, intending that such word or sound shall be heard, or that such gesture or object shall be "
        "seen, by such woman, or intrudes upon the privacy of such woman;\n"
        "(ii) conduct sexual advances, or demand sexual favors or uses verbal or non-verbal communication or "
        "physical conduct of a sexual nature which intends to annoy, insult, intimidate or threaten the other "
        "person or commits such acts at the premises of workplace, or makes submission to such conduct either "
        "explicitly or implicitly a term or condition of an individuals employment, or makes submission to or "
        "rejection of such conduct by an individual a basis for employment decision affecting such individual, or "
        "retaliates because of rejection of such behaviour, or conducts such behaviour with the intention of "
        "unreasonably interfering with an individual's work performance or creating an intimidating, hostile, or "
        "offensive working environment;\n"
        "shall be punished with imprisonment which may extend to three years or with fine up to five hundred "
        "thousand rupees or with both.\n"
        "Explanation 1.—Such behaviour might occur in public place, including, but not limited to, markets, "
        "public transport, streets or parks, or it might occur in private places including, but not limited to "
        "workplaces, private gathering, or homes.\n"
        "Explanation 2.—Workplace means, the place of work or the premises where an organization or employer "
        "operates, this may be a specific building, factory, open area or a larger geographical area where the "
        "activities of the organization are carried out. Sexual advances may occur after working hours and outside "
        "workplace. It is the access that perpetrator has to the person being harassed by virtue of a job situation "
        "or job related functions and activities.",
        cognizable=False, bailable=True, compoundable=CP, trial_court=MAG_1,
        punishment="Imprisonment which may extend to three years, or fine up to 500,000 rupees, or both.",
        notes="Source misprints corrected: 'intimitate' (to 'intimidate') and 'activities of the organization of "
              "carried out' (to 'are carried out').",
    ),
    _ppc(
        "511", "Punishment for attempting to commit offences punishable with imprisonment for life or for a "
        "shorter term", CH_PPC_XXIII,
        "Whoever attempts to commit an offence punishable by this Code with imprisonment for life, or "
        "imprisonment, or to cause such an offence to be committed, and in such attempt does any act towards the "
        "commission of the offence, shall, where no express provision is made by this Code for the punishment of "
        "such attempt be punished with imprisonment of any description provided for the offence, for a term which "
        "may extend to one-half of the longest term of imprisonment provided for that offence or with such fine "
        "[daman] as is provided for the offence, or with both.\n"
        "Illustrations\n"
        "(a) A makes an attempt to steal some jewels by breaking open a box, and finds after so opening the box, "
        "that there is no jewel in it. He has done an act towards the commission of theft, and therefore is guilty "
        "under this section.\n"
        "(b) A makes an attempt to pick the pocket of Z by thrusting his hand into Z's pocket. A fails in the "
        "attempt in consequence of Z's having nothing in his pocket. A is guilty under this section.",
        trial_court="The Court by which the offence attempted is triable",
        punishment="Up to one-half of the longest term of imprisonment provided for the offence attempted, or the "
                   "fine provided for that offence, or both.",
        notes="Bailability, cognizability and compoundability follow the offence attempted (Schedule II; CrPC "
              "s.345(3)), so they are left blank. The bracketed word '[daman]' is reproduced as it appears in the "
              "source and its exact amended form must be confirmed.",
    ),
]

CRPC_SECTIONS = [
    _crpc(
        "46", "Arrest how made", CH_CRPC_V,
        "(1) In making an arrest the police-officer or other person making the same shall actually touch or "
        "confine the body of the person to be arrested, unless there be a submission to the custody by word or "
        "action.\n"
        "(2) Resisting endeavour to arrest. If such person forcibly resists the endeavour to arrest him, or "
        "attempts to evade the arrest, such police-officer or other person may use all means necessary to effect "
        "the arrest.\n"
        "(3) Nothing in this section gives a right to cause the death of a person who is not accused of an offence "
        "punishable with death or with imprisonment for life.",
    ),
    _crpc(
        "50", "No unnecessary restraint", CH_CRPC_V,
        "The person arrested shall not be subjected to more restraint than is necessary to prevent his escape.",
    ),
    _crpc(
        "54", "When police may arrest without warrant", CH_CRPC_V,
        "(1) Any police-officer may, without an order from a Magistrate and without a warrant, arrest—\n"
        "first, any person who has been concerned in any cognizable offence or against whom a reasonable complaint "
        "has been made or credible information has been received, or a reasonable suspicion exists of his having "
        "been so concerned;\n"
        "secondly, any person having in his possession without lawful excuse, the burden of proving which excuse "
        "shall lie on such person, any implement of house-breaking;\n"
        "thirdly, any person who has been proclaimed as an offender either under this Code or by order of the "
        "Provincial Government;\n"
        "fourthly, any person in whose possession anything is found which may reasonably be suspected to be stolen "
        "property and who may reasonably be suspected of having committed an offence with reference to such thing;\n"
        "fifthly, any person who obstructs a police-officer while in the execution of his duty, or who has "
        "escaped, or attempts to escape, from lawful custody;\n"
        "sixthly, any person reasonably suspected of being a deserter from the armed forces of Pakistan;\n"
        "seventhly, any person who has been concerned in, or against whom a reasonable complaint has been made or "
        "credible information has been received or a reasonable suspicion exists of his having been concerned in, "
        "any act committed at any place out of Pakistan which, if committed in Pakistan, would have been "
        "punishable as an offence; and for which he is, under any law relating to extradition or otherwise, liable "
        "to be apprehended or detained in custody in Pakistan;\n"
        "eighthly, any released convict committing a breach of any rule made under section 565, sub-section (3);\n"
        "ninthly, any person for whose arrest a requisition has been received from another police-officer, provided "
        "that the requisition specifies the person to be arrested and the offence or other cause for which the "
        "arrest is to be made and it appears therefrom that the person might lawfully be arrested without a "
        "warrant by the officer who issued the requisition.",
        notes="Omitted / repealed words marked '* * *' in the source are not reproduced.",
    ),
    _crpc(
        "60", "Person arrested to be taken before Magistrate or officer in charge of police-station", CH_CRPC_V,
        "A police-officer making an arrest without warrant shall, without unnecessary delay and subject to the "
        "provisions herein contained as to bail, take or send the person arrested before a Magistrate having "
        "jurisdiction in the case, or before the officer in charge of a police-station.",
    ),
    _crpc(
        "61", "Person arrested not to be detained more than twenty-four hours", CH_CRPC_V,
        "No police-officer shall detain in custody a person arrested without warrant for a longer period than "
        "under all the circumstances of the case is reasonable, and such period shall not, in the absence of a "
        "special order of a Magistrate under section 167, exceed twenty-four hours exclusive of the time necessary "
        "for the journey from the place of arrest to the Magistrate's Court.",
    ),
    _crpc(
        "154", "Information in cognizable cases", CH_CRPC_XIV,
        "Every information relating to the commission of a cognizable offence if given orally to an officer in "
        "charge of a police-station, shall be reduced to writing by him or under his direction, and be read over to "
        "the informant; and every such information, whether given in writing or reduced to writing as aforesaid, "
        "shall be signed by the person giving it, and the substance thereof shall be entered in a book to be kept "
        "by such officer in such form as the Provincial Government may prescribe in this behalf:\n"
        "Provided that if the information is given by the woman against whom an offence under section 336B, "
        "section 354, section 354A, section 376 or section 509 of the Pakistan Penal Code, 1860 (Act XLV of 1860) "
        "is alleged to have been committed or attempted, then such information shall be recorded by an "
        "investigating officer in presence of a female police officer or a female family member or any other "
        "person with consent of the complainant, as the case may be.\n"
        "Provided further that if the information, given by the woman against whom an offence under section 336B, "
        "section 354, section 354A, section 376 or section 509 of the Pakistan Penal Code, 1860 (Act XLV of 1860) "
        "is alleged to have been committed or attempted, is distressed such information shall be recorded by an "
        "investigating officer at residence of the complainant or at a convenient place of the complainant's "
        "choice in presence of a police officer or family member or any other person with consent of the "
        "complainant, as the case may be.",
        notes="Source misprint corrected in the first proviso: 'than such information' (to 'then').",
    ),
    _crpc(
        "155", "Information in non-cognizable cases", CH_CRPC_XIV,
        "(1) When information is given to an officer in charge of a police-station of the commission within the "
        "limits of such station of a non-cognizable offence, he shall enter in a book to be kept as aforesaid the "
        "substance of such information and refer the informant to the Magistrate.\n"
        "(2) Investigation into non-cognizable cases. No police-officer shall investigate a non-cognizable case "
        "without the order of a Magistrate of the first or second class having power to try such case or send the "
        "same for trial to the Court of Session.\n"
        "(3) Any police-officer receiving such order may exercise the same powers in respect of the investigation "
        "(except the power to arrest without warrant) as an officer in charge of a police-station may exercise in "
        "a cognizable case.",
    ),
    _crpc(
        "156", "Investigation into cognizable cases", CH_CRPC_XIV,
        "(1) Any officer in charge of a police-station may, without the order of a Magistrate, investigate any "
        "cognizable case which a Court having jurisdiction over the local area within the limits of such station "
        "would have power to inquire into or try under the provisions of Chapter XV relating to the place of "
        "inquiry or trial.\n"
        "(2) No proceeding of a police-officer in any such case shall at any stage be called in question on the "
        "ground that the case was one which such officer was not empowered under this section to investigate.\n"
        "(3) Any Magistrate empowered under section 190 may order such an investigation as above-mentioned.\n"
        "(4) Notwithstanding anything contained in sub-sections (1), (2) or (3), no police-officer shall "
        "investigate an offence under section 497 or section 498 of the Pakistan Penal Code, except upon a "
        "complaint made by the husband of the woman, or, in his absence, by some person who had the care of such "
        "woman on his behalf at the time when such offence was committed.",
        notes="Source reads 'police-office' in sub-section (2) (corrected to 'police-officer').",
    ),
    _crpc(
        "161", "Examination of witnesses by police", CH_CRPC_XIV,
        "(1) Any police-officer making an investigation under this Chapter or any police-officer not below such "
        "rank as the Provincial Government may, by general or special order, prescribe in this behalf, acting on "
        "the requisition of such officer may examine orally any person supposed to be acquainted with the facts "
        "and circumstances of the case:\n"
        "Provided that a statement of a woman against whom an offence under section 336B, section 354, section "
        "354A, section 376 or section 509 of the Pakistan Penal Code, 1860 (Act XLV of 1860) is alleged to have "
        "been committed or attempted, shall be recorded by an investigating officer in presence of a female police "
        "officer or a female family member or other person of her choice.\n"
        "(2) Such person shall be bound to answer all questions relating to such case put to him by such officer, "
        "other than questions the answers to which would have a tendency to expose him to a criminal charge or to "
        "a penalty or forfeiture.\n"
        "(3) The police-officer may reduce into writing any statement made to him in the course of an examination "
        "under this section, and if he does so he shall make a separate record of the statement, of each such "
        "person whose statement he records.",
    ),
    _crpc(
        "169", "Release of accused when evidence deficient", CH_CRPC_XIV,
        "If, upon an investigation under this Chapter, it appears to the officer in charge of the police-station "
        "or to the police-officer making the investigation that there is not sufficient evidence or reasonable "
        "ground of suspicion to justify the forwarding of the accused to a Magistrate, such officer shall, if such "
        "person is in custody, release him on his executing a bond, with or without sureties, as such officer may "
        "direct, to appear, if and when so required, before a Magistrate empowered to take cognizance of the "
        "offence on a police-report and to try the accused or send him for trial.",
    ),
    _crpc(
        "491", "Power to issue directions of the nature of a habeas corpus", CH_CRPC_XXXVII,
        "(1) Any High Court may, whenever it thinks fit, direct—\n"
        "(a) that a person within the limits of its appellate criminal jurisdiction be brought up before the Court "
        "to be dealt with according to law;\n"
        "(b) that a person illegally or improperly detained in public or private custody within such limits be set "
        "at liberty;\n"
        "(c) that a prisoner detained in any jail situate within such limits be brought before the Court to be "
        "there examined as a witness in any matter pending or to be inquired into in such Court;\n"
        "(d) that a prisoner detained as aforesaid be brought before a Court-martial or any Commissioners for "
        "trial or to be examined touching any matter pending before such Court-martial or Commissioners "
        "respectively;\n"
        "(e) that a prisoner within such limits be removed from one custody to another for the purpose of trial; "
        "and\n"
        "(f) that the body of a defendant within such limits be brought in on the Sheriff's return of Cepi Corpus "
        "to a writ of attachment.\n"
        "(1A) The High Court may, by general or special order published in the official Gazette, direct that all or "
        "any of its powers specified in clauses (a) and (b) of sub-section (1) shall, subject to such conditions, if "
        "any, as may be specified in the order, be exercisable also by—\n"
        "(a) a Sessions Judge; or\n"
        "(b) an Additional Sessions Judge, within the territorial limits of a Sessions Division.\n"
        "(2) The High Court may, from time to time, frame rules to regulate the procedure in cases under this "
        "section.\n"
        "(3) Nothing in this section applies to persons detained under any law providing for preventive detention.",
        notes="Source misprints corrected: heading 'habeas carpus', 'be general or special order' (to 'by'), "
              "'specifed' and 'Session Division' (to 'Sessions Division').",
    ),
    _crpc(
        "496", "In what cases bail to be taken", CH_CRPC_XXXIX,
        "When any person other than a person accused of a non-bailable offence is arrested or detained without "
        "warrant by an officer in charge of a police-station, or appears or is brought before a Court, and is "
        "prepared at any time while in the custody of such officer or at any stage of the proceedings before such "
        "Court to give bail, such person shall be released on bail:\n"
        "Provided that such officer or Court, if he or it thinks fit, may, instead of taking bail from such person, "
        "discharge him on his executing a bond without sureties for his appearance as hereinafter provided:\n"
        "Provided, further, that nothing in this section shall be deemed to affect the provisions of section 107, "
        "sub-section (4), or section 117, sub-section (3).",
    ),
    _crpc(
        "497", "When bail may be taken in case of non-bailable offence", CH_CRPC_XXXIX,
        "(1) When any person accused of any non-bailable offence is arrested or detained without warrant by an "
        "officer in charge of a police station, or appears or is brought before a Court, he may be released on "
        "bail, but he shall not be so released if there appear reasonable grounds for believing that he has been "
        "guilty of an offence punishable with death or imprisonment for life or imprisonment for ten years:\n"
        "Provided that the Court may direct that any person under the age of sixteen years or any woman or any "
        "sick or infirm person accused of such an offence be released on bail:\n"
        "Provided further that where a woman accused of an offence is refused bail under the foregoing proviso, "
        "she shall be released on bail if she has been detained for a continuous period of six months and whose "
        "trial for such offence has not been concluded, unless the court is of the opinion that the delay in the "
        "trial of the accused has been occasioned by an act or omission of the accused or any other person acting "
        "on her behalf.\n"
        "Provided further that the Court shall, except where it is of the opinion that the delay in the trial of "
        "the accused has been occasioned by an act or omission of the accused or any other person acting on his "
        "behalf, direct that any person shall be released on bail—\n"
        "(a) who, being accused of any offence not punishable with death, has been detained for such offence for a "
        "continuous period exceeding one year or in case of a woman exceeding six months and whose trial for such "
        "offence has not concluded; or\n"
        "(b) who, being accused of an offence punishable with death, has been detained for such offence for a "
        "continuous period exceeding two years and in case of woman exceeding one year and whose trial for such "
        "offence has not concluded:\n"
        "Provided further that the provisions of the foregoing proviso shall not apply to a previously convicted "
        "offender for an offence punishable with death or imprisonment for life or to a person who, in the opinion "
        "of the court, is a hardened, desperate or dangerous criminal or is accused of an act of terrorism "
        "punishable with death or imprisonment for life.\n"
        "(2) If it appears to such officer or Court at any stage of the investigation, inquiry or trial, as the case "
        "may be, that there are not reasonable grounds for believing that the accused has committed a non-bailable "
        "offence, but that there are sufficient grounds for further inquiry into his guilt, the accused shall, "
        "pending such inquiry, be released on bail, or, at the discretion of such officer or Court, on the "
        "execution by him of a bond without sureties for his appearance as hereinafter provided.\n"
        "(3) An officer or a Court releasing any person on bail under sub-section (1) or sub-section (2) shall "
        "record in writing his or its reasons for so doing.\n"
        "(4) If, at any time after the conclusion of the trial of a person accused of a non-bailable offence and "
        "before judgment is delivered, the Court is of opinion that there are reasonable grounds for believing that "
        "the accused is not guilty of any such offence, it shall release the accused, if he is in custody on the "
        "execution by him of a bond without sureties for his appearance to hear judgment delivered.\n"
        "(5) A High Court or Court of Session and, in the case of a person released by itself, any other Court may "
        "cause any person who has been released under this section to be arrested and may commit him to custody.",
        notes="Source misprint corrected in clause (b): 'tiral' (to 'trial').",
    ),
    _crpc(
        "498", "Power to direct admission to bail or reduction of bail", CH_CRPC_XXXIX,
        "The amount of every bond executed under this Chapter shall be fixed with due regard to the circumstances "
        "of the case, and shall not be excessive; and the High Court or Court of Session may, in any case, whether "
        "there be an appeal on conviction or not, direct that any person be admitted to bail, or that the bail "
        "required by a police-officer or Magistrate be reduced.",
    ),
    _crpc(
        "561-A", "Saving of inherent power of High Court", CH_CRPC_XLVI,
        "Nothing in this Code shall be deemed to limit or affect the inherent power of the High Court to make such "
        "order as may be necessary to give effect to any order under this Code, or to prevent abuse of the process "
        "of any Court or otherwise to secure the ends of justice.",
    ),
]

STATUTE_RECORDS = PPC_SECTIONS + CRPC_SECTIONS
# Backwards-compatible name used by earlier code and tests.
STATUTE_FIXTURES = STATUTE_RECORDS

_SEEDED_FIELDS = (
    "title", "chapter", "text_en", "kind", "bailable", "cognizable", "compoundable", "trial_court",
    "punishment", "source_ref", "version", "review_notes",
)


def seed_statutes(db: Session) -> dict[str, int]:
    """Insert or update the statute records. Returns counts for logging and tests."""
    counts = {"inserted": 0, "updated": 0, "unchanged": 0, "kept_admin_edit": 0, "removed_placeholders": 0}
    wanted: set[tuple[str, str]] = set()
    for record in STATUTE_RECORDS:
        key = (record["law"], record["section_number"])
        wanted.add(key)
        existing = db.scalar(
            select(StatuteSection).where(
                StatuteSection.law == record["law"], StatuteSection.section_number == record["section_number"]
            )
        )
        if existing is None:
            # Older seeds stored numbers without hyphens (e.g. "489F"); adopt that row instead of duplicating it.
            existing = db.scalar(
                select(StatuteSection).where(
                    StatuteSection.law == record["law"],
                    StatuteSection.section_number == record["section_number"].replace("-", ""),
                )
            )
            if existing is not None and not existing.edited_by_admin:
                existing.section_number = record["section_number"]
        if existing is None:
            db.add(
                StatuteSection(
                    **record,
                    reviewed_by_advisor=False,
                    review_status=ReviewStatus.PENDING_LEGAL_REVIEW.value,
                )
            )
            counts["inserted"] += 1
            continue
        if existing.edited_by_admin:
            counts["kept_admin_edit"] += 1
            continue
        changed = False
        for field in _SEEDED_FIELDS:
            if getattr(existing, field) != record[field]:
                setattr(existing, field, record[field])
                changed = True
        # Seeded content is never advisor-reviewed; review is recorded by an admin edit.
        if existing.reviewed_by_advisor or existing.review_status != ReviewStatus.PENDING_LEGAL_REVIEW.value:
            existing.reviewed_by_advisor = False
            existing.review_status = ReviewStatus.PENDING_LEGAL_REVIEW.value
            changed = True
        counts["updated" if changed else "unchanged"] += 1

    for row in db.scalars(select(StatuteSection).where(StatuteSection.version.like("fixture-%"))).all():
        if (row.law, row.section_number) not in wanted and not row.edited_by_admin:
            db.delete(row)
            counts["removed_placeholders"] += 1
    db.commit()
    return counts
