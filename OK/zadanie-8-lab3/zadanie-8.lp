{ tree(X,Y) : edge(X,Y) }.

adj(X,Y) :- tree(X,Y).
adj(Y,X) :- tree(X,Y).

:- #count{ X,Y : tree(X,Y) } != N - 1, N = #count{ V : node(V) }.

root(R) :- R = #min{ V : node(V) }.
reach(R) :- root(R).
reach(Y) :- reach(X), adj(X,Y).
:- node(V), not reach(V).

leaf(V) :- node(V), #count{ U : adj(V,U) } = 1.

#maximize{ 1,V : leaf(V) }.

#show tree/2.
#show leaf/1.
