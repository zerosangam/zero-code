#include <stdio.h>

int main()
{
    int n, m;
    printf("Ente first number : \n");
    scanf("%d", &n);

    printf("Ente second number : \n");
    scanf("%d", &m);
    int max = (n < m) ? m : n;
    printf("Your max numbe is : %d\n",max);
    return 0;
}