"""Deterministically scored diagnostic items anchored to course pages."""
import hashlib
import random
import re

from service.concepts import pattern

# Question, explanation, and terms for choosing a useful review page.
BANK = {
    "Protocol stack": ("What organizes communication into layers with distinct responsibilities?",
                       "A protocol stack separates responsibilities into layers.", "layers"),
    "Packet switching": ("Which approach shares links by sending discrete units from different users over them?",
                         "Packet switching lets packets share a link without reserving a dedicated circuit.", "link"),
    "Circuit switching": ("Which approach reserves a dedicated path for a call?",
                          "Circuit switching reserves resources for the duration of a connection.", "dedicated"),
    "Application layer": ("Which layer defines the messages exchanged by a browser and web server?",
                          "The application layer defines protocols such as HTTP.", "http"),
    "DNS": ("Which service lets a client resolve a host name to an IP address?",
            "DNS maps names to records, including IP addresses.", "hostname|translation|aliasing"),
    "HTTP": ("Which application protocol uses GET requests and status codes such as 404?",
             "HTTP defines web requests and responses.", "get filename|request methods"),
    "Transport layer": ("Which layer handles process-to-process delivery using port numbers?",
                        "Transport protocols use ports to distinguish applications on a host.", "port"),
    "UDP": ("Which transport protocol sends datagrams without a connection handshake?",
            "UDP provides connectionless datagram delivery without built-in retransmission.", "connectionless"),
    "TCP": ("Which transport protocol provides a reliable, ordered byte stream?",
            "TCP uses sequence numbers, acknowledgements and retransmission to deliver bytes in order.", "byte stream|reliable|end-to-end"),
    "Flow control": ("A slow receiver advertises a smaller window to protect its buffer. Which mechanism is this?",
                     "Flow control limits sending according to receiver capacity.", "receiver"),
    "Congestion control": ("A sender reduces its sending rate after detecting network overload. Which mechanism is this?",
                           "Congestion control responds to network capacity, while flow control protects the receiver.", "sending|too many|aimd|rate"),
    "Network layer": ("Which layer handles delivery of IP packets across interconnected networks?",
                      "The network layer provides logical addressing and packet forwarding.", "datagram|encapsulates"),
    "IP address": ("What logical identifier is assigned to a network interface for IP delivery?",
                   "An IP address identifies an interface for network-layer delivery.", "interface"),
    "Subnet": ("What is a subdivision of an IP network identified by a shared prefix?",
               "A subnet groups addresses under a common network prefix.", "mask|cidr|prefix"),
    "DHCP": ("Which protocol leases an address and configuration to a new host?",
             "DHCP supplies hosts with network configuration, including an IP address.", "dynamically|configuration|lease"),
    "NAT": ("Which mechanism rewrites internal addresses so devices can share a public IP?",
            "NAT translates addresses between private and public networks.", "private"),
    "Routing": ("Which process determines paths through a network before packets use them?",
                "Routing computes paths. Forwarding uses a table to move individual packets.", "path"),
    "Distance vector": ("Which routing approach exchanges destination cost estimates with neighbors?",
                        "Distance vector routing combines neighbors’ distance estimates with local link costs.", "neighbor|update|cost"),
    "Link state": ("Which routing approach distributes local connectivity information so routers can reconstruct the topology?",
                   "Link state routing distributes link information and computes paths from a topology map.", "flooding|routers|reliably"),
    "BGP": ("Which routing protocol exchanges reachability information between autonomous systems?",
            "BGP advertises routes between autonomous systems and supports policy-based routing.", "autonomous"),
    "Forwarding": ("Which operation uses a lookup table to send an arriving packet to its output port?",
                   "Forwarding applies a local lookup decision to an individual packet.", "table"),
    "Switching fabric": ("Which internal router component transfers packets from input ports to output ports?",
                         "The switching fabric connects the input side of a router to its output side.", "port"),
}


def passages(raw, regex):
    for part in re.split(r"(?<=[.!?])\s+|[•▪]|\n\s*\n", raw):
        text = " ".join(part.split())
        if len(text) > 320 or re.search(r"https?://|www\.", text, re.I):
            continue
        if len(regex.findall(text)) != 1:
            continue
        context = regex.sub("", text)
        if len(context.strip()) >= 20 and len(re.findall(r"\b[^\W\d_]{2,}\b", context)) >= 4:
            yield text


def items(graph, pages):
    result = {}
    prompts = set()
    ambiguous = set()
    for node in graph["nodes"]:
        label = node["label"]
        if not node["refs"] or label.startswith("Lecture "):
            continue
        regex = pattern(label)
        template = BANK.get(label) if graph["curated"] else None
        candidates = []
        for (document, page), raw in pages.items():
            if not regex.search(raw):
                continue
            ref = dict(document=document, page=page)
            penalty = 200 * (page == 1)
            if not template:
                for excerpt in passages(raw, regex):
                    candidates.append((min(len(excerpt), 180) - penalty, ref, excerpt))
                continue
            text = " ".join(raw.split())
            keywords = set(re.findall(r"[a-z]{5,}", " ".join(template[:2]).lower()))
            for match in regex.finditer(text):
                start = max(0, min(match.start() - 150, len(text) - 420))
                excerpt = text[text.rfind(" ", 0, start) + 1:start + 420]
                words = set(re.findall(r"[a-z]+", excerpt.lower()))
                score = min(len(text), 270) - penalty + 60 * len(words & keywords)
                for cue in template[2].split("|"):
                    if re.search(r"\b" + re.escape(cue) + r"\b", excerpt, re.I):
                        score += 220
                candidates.append((score, ref, excerpt))
        if not candidates:
            continue
        _, ref, excerpt = max(candidates, key=lambda c: c[0])
        if template:
            question, explanation, _ = template
        else:
            masked = regex.sub("____", excerpt)
            question = "Which term fills the blank in this passage?\n\n" + masked
            explanation = "The source uses “" + label + "”."
        if question in prompts:
            ambiguous.add(question)
        prompts.add(question)
        result[label] = dict(question=question, explanation=explanation, ref=ref, excerpt=excerpt)
    return {k: v for k, v in result.items() if v["question"] not in ambiguous}


def next_item(graph, answers, focus=None):
    bank = graph["items"]
    remaining = [label for label in bank if label not in answers]
    if not remaining or len(answers) >= 3:
        return None
    edges = graph["edges"]
    if focus in remaining:
        target = focus
    elif answers:
        last = next(reversed(answers))
        a, b = ("source", "target") if answers[last] else ("target", "source")
        target = next((e[b] for e in edges if e[a] == last and e[b] in remaining), remaining[0])
    else:
        target = random.choice(remaining)
    distractors = [label for label in bank if label != target and label.casefold() not in bank[target]["question"].casefold()]
    if not distractors:
        distractors = [label for label in bank if label != target]
    choices = [target] + random.sample(distractors, min(3, len(distractors)))
    random.shuffle(choices)
    return dict(question=bank[target]["question"], choices=choices,
                id=hashlib.sha256(bank[target]["question"].encode()).hexdigest()[:24])


def grade(graph, key, choice):
    for label, item in graph["items"].items():
        if hashlib.sha256(item["question"].encode()).hexdigest()[:24] == key:
            return dict(**item, label=label, correct=choice == label)
    raise ValueError("Unknown question")
