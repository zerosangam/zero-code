#include <stdio.h>

int main()
{
    char ch[50];
    int n;
    printf("Enter your name : \n");
    scanf(" %s", &ch);
    printf("Enter your time : \n");
    scanf("%d", &n);
    for (int i = 0; i < n; i++)
    {
        printf("%s\n", ch);
    }

    return 0;
}